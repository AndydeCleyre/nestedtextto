"""Test JSON <-> NestedText."""

import json
from typing import cast

from plumbum import LocalPath, local
from ward import test
from ward.expect import assert_equal, assert_is

from .commands import json2nt, nt2json
from .utils import assert_file_content, casting_args_from_schema_file

SAMPLES = local.path(__file__).up() / 'samples' / 'json'


@test("JSON Lines -> NestedText")
def _():
    expected_file = SAMPLES / 'lines.nt'
    output = json2nt(SAMPLES / 'lines.jsonl')
    assert_file_content(expected_file, output)


for input_json_name, output_nt_name in {
    'untyped': 'base',
    'typed_all': 'typed_round_trip',
}.items():

    @test(f"JSON -> NestedText [{input_json_name}]")
    def _(input_json_name: str = input_json_name, output_nt_name: str = output_nt_name):
        expected_file = SAMPLES / f"{output_nt_name}.nt"
        output = json2nt(SAMPLES / f"{input_json_name}.json")
        assert_file_content(expected_file, output)


@test("NestedText -> JSON [untyped]")
def _():
    expected_file = SAMPLES / 'untyped.json'
    output = nt2json(SAMPLES / 'base.nt')
    assert_file_content(expected_file, output)


@test("NestedText -> JSON [top level array]")
def _():
    expected_file = SAMPLES / 'lines.json'
    output = nt2json(SAMPLES / 'lines.nt')
    assert_file_content(expected_file, output)


for schema_file in SAMPLES // 'base.*.types.nt':

    @test(f"NestedText -> JSON [schema file: {schema_file.name}]")
    def _(schema_file: LocalPath = schema_file):
        expected_file = SAMPLES / f"typed_{schema_file.name.split('.')[1]}.json"
        output = nt2json(SAMPLES / 'base.nt', schema_files=(schema_file,))
        assert_file_content(expected_file, output)

    @test(f"NestedText -> JSON [casting args from schema: {schema_file.name}]")
    def _(schema_file: LocalPath = schema_file):
        casting_args = casting_args_from_schema_file(schema_file)
        expected_file = SAMPLES / f"typed_{schema_file.name.split('.')[1]}.json"
        output = nt2json(SAMPLES / 'base.nt', **casting_args)
        assert_file_content(expected_file, output)


@test("NestedText -> JSON [blend schema file with casting args]")
def _():
    expected_file = SAMPLES / 'typed_all.json'
    output = nt2json(
        SAMPLES / 'base.nt',
        schema_files=(SAMPLES / 'base.bool_null.types.nt',),
        **casting_args_from_schema_file(SAMPLES / 'base.num.types.nt'),
    )
    assert_file_content(expected_file, output)


@test("NestedText -> JSON [blend schema files]")
def _():
    expected_file = SAMPLES / 'typed_all.json'
    output = nt2json(
        SAMPLES / 'base.nt',
        schema_files=(SAMPLES / 'base.bool_null.types.nt', SAMPLES / 'base.num.types.nt'),
    )
    assert_file_content(expected_file, output)


@test("JSON -> schema, NestedText -> JSON [generate schema from typed_all.json]")
def _():
    expected_file = SAMPLES / 'typed_all.json'
    schema_content = json2nt(expected_file, to_schema=True)
    with local.tempdir() as tmp:
        schema_file = cast(LocalPath, tmp / 'schema.nt')
        schema_file.write(schema_content, 'utf-8')
        output = nt2json(SAMPLES / 'base.nt', schema_files=(schema_file,))
    assert_file_content(expected_file, output)


@test("NestedText -> JSON [large decimal integers]")
def _():
    with local.tempdir() as tmp:
        source = cast(LocalPath, tmp / 'large.nt')
        source.write(
            'positive: 9007199254740993\nnegative: -9007199254740993\n'
            'maximum: 9223372036854775807\n',
            'utf-8',
        )
        output = nt2json(source, num_paths=('positive', 'negative', 'maximum'))
        assert_equal(
            json.loads(output),
            {
                'positive': 9007199254740993,
                'negative': -9007199254740993,
                'maximum': 9223372036854775807,
            },
            "integer literals retain their exact values",
        )


@test("JSON -> NestedText -> JSON [large integers with generated schema]")
def _():
    expected = {'id': 9007199254740993, 'negative': -9223372036854775807}
    with local.tempdir() as tmp:
        source = cast(LocalPath, tmp / 'source.json')
        intermediate = cast(LocalPath, tmp / 'intermediate.nt')
        schema = cast(LocalPath, tmp / 'schema.nt')
        source.write(json.dumps(expected), 'utf-8')
        intermediate.write(json2nt(source), 'utf-8')
        schema.write(json2nt(source, to_schema=True), 'utf-8')
        assert_equal(
            json.loads(nt2json(intermediate, schema_files=(schema,))),
            expected,
            "large integers survive the generated-schema round trip",
        )


@test("NestedText -> JSON [number syntax compatibility]")
def _():
    with local.tempdir() as tmp:
        source = cast(LocalPath, tmp / 'numbers.nt')
        source.write(
            'fraction: 1.25\nwhole: 1.0\nexponent: 1e3\nhex: 0xdecaf\n'
            'octal: 0o177\nbinary: 0b101\nleading: 00021\nseparators: 1_234\n'
            'signed: +123\n',
            'utf-8',
        )
        expected = {
            'fraction': 1.25,
            'whole': 1,
            'exponent': 1000,
            'hex': 912559,
            'octal': 127,
            'binary': 5,
            'leading': 21,
            'separators': 1234,
            'signed': 123,
        }
        output = json.loads(nt2json(source, num_paths=tuple(expected)))
        assert_equal(output, expected, "other number formats remain unchanged")
        assert_is(type(output['fraction']), float, 'fraction is a float')
        assert_is(type(output['whole']), int, 'integral float syntax is still cast to int')
