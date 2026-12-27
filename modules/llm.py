"""The one place the pipeline talks to ChatGPT.

Every call is logged the same way and leaves the same artifacts behind - the exact
system prompt, the exact user text, the raw reply, the token counts and the latency -
so any answer the model gave can be reread later next to the prompt that produced it.
"""

import base64
import os
import re
import time

import config
from core import logging_setup
from core.pipeline import StageError

log = logging_setup.get_logger('generator')


def read_env_file(path):
    """Return the NAME=value lines of a .env file as a dict.

    Blank lines and lines starting with # are skipped, an optional leading `export ` is
    allowed, and quotes around a value are removed. A missing file gives {}.
    """
    values = {}
    if not os.path.exists(path):
        return values
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            name, value = line.split('=', 1)
            name = name.strip()
            if name.startswith('export '):
                name = name[len('export '):].strip()
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in '"\'':
                value = value[1:-1]
            values[name] = value
    return values


def load_api_key():
    """Return OPENAI_API_KEY from the shell, or else from the .env file (config.ENV_FILE)."""
    key = os.environ.get('OPENAI_API_KEY', '').strip()
    if key:
        return key
    key = read_env_file(config.ENV_FILE).get('OPENAI_API_KEY', '').strip()
    if not key:
        raise StageError(
            f'No OpenAI API key. Add the line OPENAI_API_KEY=<your key> to '
            f'{config.ENV_FILE}.')
    return key


def _rejects_temperature(error):
    """True when the API refused the call only because of the temperature argument."""
    text = str(error)
    return 'temperature' in text and (
        'unsupported_value' in text or 'does not support' in text
        or 'Unsupported parameter' in text or 'unsupported_parameter' in text)


def reasoning_effort_for(model, effort):
    """The effort that is really sent: only a Responses API model takes one."""
    return effort if model in config.RESPONSES_API_MODELS else None


def temperature_for(model, temperature):
    """The temperature that is really sent: a Responses API model refuses one."""
    return None if model in config.RESPONSES_API_MODELS else temperature


def _responses_arguments(model, system_prompt, user_content, response_format,
                         reasoning_effort):
    """The same request, written for the Responses API."""
    content = []
    for part in user_content:
        if part['type'] == 'image_url':
            content.append({'type': 'input_image', 'image_url': part['image_url']['url'],
                            'detail': part['image_url']['detail']})
        else:
            content.append({'type': 'input_text', 'text': part['text']})
    arguments = {
        'model': model,
        'instructions': system_prompt,
        'input': [{'role': 'user', 'content': content}],
    }
    if reasoning_effort:
        arguments['reasoning'] = {'effort': reasoning_effort}
    if response_format is not None:
        arguments['text'] = {'format': {'type': 'json_schema',
                                        **response_format['json_schema']}}
    return arguments


def readable_error(error):
    """Turn an API error into one sentence a person can act on.

    The client raises with the whole JSON body attached, which is unreadable in a
    status line, so the common cases get their own wording and anything else is
    shortened to the message the service sent.
    """
    text = str(error)
    code = ''
    match = re.search(r"'code': '([^']+)'", text)
    if match:
        code = match.group(1)

    if code in ('credit_balance_exhausted', 'insufficient_quota'):
        return ('The OpenAI account has no credits left — add credits at '
                'platform.openai.com/settings/organization/billing, then run again.')
    if code == 'invalid_api_key' or 'Incorrect API key' in text:
        return (f'The API key was rejected. Check the OPENAI_API_KEY line in '
                f'{config.ENV_FILE}.')
    if code == 'model_not_found' or 'does not exist' in text:
        return 'This account cannot use that model — choose another one and run again.'
    if code == 'rate_limit_exceeded':
        return 'The model is rate limiting this account — wait a moment and run again.'
    if 'Connection' in type(error).__name__ or 'Timeout' in type(error).__name__:
        return f'Could not reach the API ({type(error).__name__}). Check the connection.'

    message = re.search(r"'message': '([^']+)'", text)
    return f'The model call failed: {message.group(1) if message else text}'


def _number(value, *names):
    """A nested attribute of the usage object, or None when the API did not report it."""
    for name in names:
        value = getattr(value, name, None)
        if value is None:
            return None
    return value


def call_record(tag, model, response, use_responses, seconds, started):
    """One model call as the evaluation counts it: the model asked for and the model the
    API reported, every token number, the seconds, and the full usage the API sent."""
    usage = getattr(response, 'usage', None)
    if use_responses:
        numbers = {
            'input_tokens': _number(usage, 'input_tokens'),
            'cached_input_tokens': _number(usage, 'input_tokens_details', 'cached_tokens'),
            'output_tokens': _number(usage, 'output_tokens'),
            'reasoning_tokens': _number(usage, 'output_tokens_details', 'reasoning_tokens'),
        }
    else:
        numbers = {
            'input_tokens': _number(usage, 'prompt_tokens'),
            'cached_input_tokens': _number(usage, 'prompt_tokens_details', 'cached_tokens'),
            'output_tokens': _number(usage, 'completion_tokens'),
            'reasoning_tokens': _number(usage, 'completion_tokens_details',
                                        'reasoning_tokens'),
        }
    try:
        full = usage.model_dump() if usage is not None else None
    except Exception:  # noqa: BLE001 - the full usage is a record, never a reason to fail
        full = str(usage)
    return {'tag': tag, 'model': model, 'model_reported': getattr(response, 'model', None),
            **numbers, 'seconds': round(seconds, 3),
            'time': time.strftime('%Y-%m-%dT%H:%M:%S', time.localtime(started)),
            'usage': full}


def encode_image(path):
    """Return a base64 data url for a scene photo, or None when there is no photo."""
    if not path or not os.path.exists(path):
        return None
    with open(path, 'rb') as f:
        return 'data:image/jpeg;base64,' + base64.b64encode(f.read()).decode('utf-8')


def ask(system_prompt, text, model, temperature, logger, context=None,
        image_path=None, tag='llm', response_format=None, reasoning_effort=None):
    """Send one model call and return ``{'text', 'usage', 'seconds', 'model'}``.

    Args:
        system_prompt: the developer message, the whole instruction set.
        text: the user message - the command.
        model, temperature: which model to ask and how deterministic to be. A model
            called through the Responses API is sent no temperature.
        logger: the calling module's logger, so the call appears in its own log file.
        context: the RunContext, when the prompt and reply should be saved as artifacts.
            When it has a list ``llm_calls`` (the evaluation's job context), every call
            is added to it with its tokens (``call_record``).
        image_path: a scene photo to attach to the user message.
        tag: artifact name prefix, for example 'attempts/01/generation' or
            'attempts/01/judge'. It may contain folders, which are created.
        response_format: an API response-format object, used by the judge to request
            its judgement form as structured output. Omitted when None.
        reasoning_effort: 'low', 'medium' or 'high'. Sent only to a model that is called
            through the Responses API (``config.RESPONSES_API_MODELS``).

    Returns:
        dict with the reply text, token usage, elapsed seconds and the model used, plus
        an ``artifacts`` mapping of what was written to disk.
    """
    from openai import OpenAI  # Imported lazily so the GUI starts without the package.

    user_content = []
    image_url = encode_image(image_path)
    if image_url:
        user_content.append({'type': 'image_url',
                             'image_url': {'url': image_url, 'detail': 'high'}})
    user_content.append({'type': 'text', 'text': str(text)})

    artifacts = {}
    if context is not None:
        artifacts[f'{tag} prompt'] = context.write_text(
            f'{tag}/system_prompt.txt', system_prompt)
        artifacts[f'{tag} input'] = context.write_text(f'{tag}/user_message.txt', text)

    logging_setup.event(
        logger, 'llm.request', f'asking {model} ({len(system_prompt)} chars of prompt'
                               f'{", photo attached" if image_url else ""})',
        model=model, temperature=temperature_for(model, temperature),
        prompt_chars=len(system_prompt),
        image=bool(image_url), user_text=str(text),
        reasoning_effort=reasoning_effort_for(model, reasoning_effort))

    client = OpenAI(api_key=load_api_key())
    use_responses = model in config.RESPONSES_API_MODELS
    if use_responses:
        arguments = _responses_arguments(model, system_prompt, user_content,
                                         response_format, reasoning_effort)
        create = client.responses.create
    else:
        arguments = {
            'model': model,
            'temperature': temperature,
            'messages': [
                {'role': 'developer', 'content': system_prompt},
                {'role': 'user', 'content': user_content},
            ],
        }
        if response_format is not None:
            arguments['response_format'] = response_format
        create = client.chat.completions.create

    started = time.time()
    try:
        response = create(**arguments)
    except Exception as error:  # noqa: BLE001 - turn any client error into a stage error
        if _rejects_temperature(error) and 'temperature' in arguments:
            # Some models accept only their default temperature. Drop it and say so,
            # rather than failing the run over a parameter we only set for determinism.
            logger.warning('%s does not accept temperature=%s; retrying without it',
                           model, temperature)
            arguments.pop('temperature')
            try:
                response = create(**arguments)
            except Exception as retry_error:  # noqa: BLE001
                logger.error('the model call failed: %s', retry_error)
                raise StageError(readable_error(retry_error)) from retry_error
        else:
            logger.error('the model call failed: %s', error)
            raise StageError(readable_error(error)) from error

    seconds = time.time() - started
    usage = {}
    if use_responses:
        answer = (response.output_text or '').strip()
        if getattr(response, 'usage', None):
            usage = {
                'prompt_tokens': response.usage.input_tokens,
                'completion_tokens': response.usage.output_tokens,
                'total_tokens': response.usage.total_tokens,
            }
    else:
        answer = (response.choices[0].message.content or '').strip()
        if getattr(response, 'usage', None):
            usage = {
                'prompt_tokens': response.usage.prompt_tokens,
                'completion_tokens': response.usage.completion_tokens,
                'total_tokens': response.usage.total_tokens,
            }

    if context is not None:
        artifacts[f'{tag} reply'] = context.write_text(f'{tag}/raw_reply.txt', answer)
    calls = getattr(context, 'llm_calls', None)
    if isinstance(calls, list):
        calls.append(call_record(tag, model, response, use_responses, seconds, started))

    logging_setup.event(
        logger, 'llm.response',
        f'{model} replied in {seconds:.2f}s ({usage.get("total_tokens", "?")} tokens)',
        model=model, seconds=round(seconds, 3), **usage)
    logger.debug('raw reply:\n%s', answer)

    return {'text': answer, 'usage': usage, 'seconds': seconds,
            'model': model, 'artifacts': artifacts}
