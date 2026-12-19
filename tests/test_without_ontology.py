"""A run without the ontology: its prompts leave the ontology out, its syntax check refuses it."""

import re

from modules import modes, xml_tree
from modules.prompt_files import load_prompt

# "block" is left out: it is also an ordinary word in the prompts ("xml code block").
REFUSED = ('liquid_vessel', 'closure', 'receptacle', 'carrier', 'tube_holder',
           'pour_container', 'closable', 'area')


def test_prompts_without_the_ontology_name_none_of_its_words():
    for mode in modes.MODES.values():
        for path in (mode.creator_prompt, mode.judge_prompt):
            if path is None:
                continue
            text = load_prompt(path, use_ontology=False)
            found = [word for word in REFUSED if re.search(rf'\b{word}\b', text)]
            assert not found, f'{modes.relative(path)} names {found}'


def _tree(find):
    return f'''<root main_tree_to_execute="MainTree">
  <BehaviorTree ID="MainTree">
    <Sequence name="Root" memory="true">
      {find}
      <FindOne name="FindBox" key="box" type="box" color="red"/>
      <ForEach name="ForEachThing" source_key="things" target_key="thing">
        <Place name="PlaceThing" obj="{{thing}}" location="{{box}}"/>
      </ForEach>
    </Sequence>
  </BehaviorTree>
</root>'''


def test_the_syntax_check_refuses_a_class_and_an_area_only_without_the_ontology():
    for find in ('<FindAll name="FindThings" key="things" type="block"/>',
                 '<FindAll name="FindThings" key="things" type="cube" area="left"/>'):
        with_checks, _, _ = xml_tree.check_xml(_tree(find), use_ontology=True)
        without_checks, _, _ = xml_tree.check_xml(_tree(find), use_ontology=False)
        assert xml_tree.passed(with_checks), find
        assert not xml_tree.passed(without_checks), find
