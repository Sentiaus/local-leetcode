import ast
import json
import re

from validate import fill_empty_bodies

decoder = json.JSONDecoder()
NAME_PATTERN = re.compile(r"\s*([A-Za-z_]\w*)\s*=\s*")
SECTION_PATTERN = re.compile(r"Input:?\s*(.*?)\s*Output:?\s*(.*?)\s*(?:Explanation:?.*)?$", re.S)


def read_value(text, position):
    while position < len(text) and text[position].isspace():
        position += 1
    return decoder.raw_decode(text, position)


def is_only_whitespace_after(text, position):
    return text[position:].strip() == ""


def find_starter_shape(starter):
    tree = ast.parse(fill_empty_bodies(starter))
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
    if len(classes) != 1:
        return None
    the_class = classes[0]
    methods = [node for node in the_class.body if isinstance(node, ast.FunctionDef)]
    if the_class.name == "Solution":
        public_methods = [method for method in methods if not method.name.startswith("_")]
        if len(public_methods) != 1:
            return None
        method = public_methods[0]
        parameters = []
        parameter_types = {}
        for argument in method.args.args[1:]:
            parameters.append(argument.arg)
            if argument.annotation is not None:
                parameter_types[argument.arg] = ast.unparse(argument.annotation)
        return_type = ast.unparse(method.returns) if method.returns is not None else None
        return {
            "kind": "function",
            "method": method.name,
            "parameters": parameters,
            "parameter_types": parameter_types,
            "return_type": return_type,
        }
    return {"kind": "design", "class_name": the_class.name}


def parse_function_example(input_text, output_text, parameters):
    arguments = {}
    position = 0
    while position < len(input_text):
        match = NAME_PATTERN.match(input_text, position)
        if match is None:
            raise ValueError("Input is not in 'name = value' form")
        value, position = read_value(input_text, match.end())
        arguments[match.group(1)] = value
        while position < len(input_text) and input_text[position] in ", \n":
            position += 1

    if list(arguments.keys()) != parameters:
        raise ValueError(f"Input names {list(arguments.keys())} don't match the method parameters {parameters}")

    expected, end = read_value(output_text, 0)
    if not is_only_whitespace_after(output_text, end):
        raise ValueError("Output has extra text after the value")
    return {"arguments": arguments}, expected


def parse_design_example(input_text, output_text, class_name):
    operations, position = read_value(input_text, 0)
    arguments, position = read_value(input_text, position)
    if not is_only_whitespace_after(input_text, position):
        raise ValueError("Input has extra text after the two lists")
    expected, end = read_value(output_text, 0)
    if not is_only_whitespace_after(output_text, end):
        raise ValueError("Output has extra text after the list")

    if not (isinstance(operations, list) and isinstance(arguments, list) and isinstance(expected, list)):
        raise ValueError("Design examples need lists of operations, arguments, and outputs")
    if not (len(operations) == len(arguments) == len(expected)):
        raise ValueError("Operations, arguments, and outputs have different lengths")
    if len(operations) == 0 or operations[0] != class_name:
        raise ValueError(f"First operation should be '{class_name}'")
    return {"operations": operations, "arguments": arguments}, expected


def parse_examples(examples, starter):
    """Returns (test_cases, skipped). Each skipped item has the example number and the reason."""
    test_cases = []
    skipped = []

    shape = find_starter_shape(starter)
    if shape is None:
        for number, example in enumerate(examples, start=1):
            skipped.append({"example_num": number, "reason": "Starter code shape is not supported"})
        return test_cases, skipped

    for number, example in enumerate(examples, start=1):
        # Scraped examples contain non-breaking spaces, which JSON doesn't accept as whitespace.
        text = example["example_text"].replace("\xa0", " ")
        sections = SECTION_PATTERN.search(text)
        if sections is None:
            skipped.append({"example_num": number, "reason": "No 'Input' and 'Output' sections found"})
            continue
        input_text, output_text = sections.group(1), sections.group(2)
        try:
            if shape["kind"] == "function":
                test_input, expected = parse_function_example(input_text, output_text, shape["parameters"])
            else:
                test_input, expected = parse_design_example(input_text, output_text, shape["class_name"])
        except ValueError as error:
            skipped.append({"example_num": number, "reason": str(error)})
            continue
        test_cases.append({"kind": shape["kind"], "input": test_input, "expected": expected})

    return test_cases, skipped
