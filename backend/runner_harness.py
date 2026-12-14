# Runs inside the runner container, not the backend. Reads one test from stdin
# and prints one JSON line: {"ok": true, "result": ..., "stdout": ...} or {"ok": false, "error": ..., "stdout": ...}.
import contextlib
import io
import json
import sys
import traceback

sys.setrecursionlimit(10000)

PRELUDE = """
from typing import *
import collections, heapq, bisect, math, itertools, functools, string, re, operator
from collections import *
from heapq import *
from bisect import *
from math import *
from itertools import *
from functools import *


class ListNode:
    def __init__(self, val=0, next=None):
        self.val = val
        self.next = next


class TreeNode:
    def __init__(self, val=0, left=None, right=None):
        self.val = val
        self.left = left
        self.right = right
"""


def array_to_linked_list(values, namespace):
    head = None
    for value in reversed(values):
        head = namespace["ListNode"](value, head)
    return head


def linked_list_to_array(head):
    values = []
    while head is not None:
        values.append(head.val)
        head = head.next
        if len(values) > 100000:
            raise ValueError("Linked list is too long or has a cycle")
    return values


def array_to_tree(values, namespace):
    if not values or values[0] is None:
        return None
    TreeNode = namespace["TreeNode"]
    root = TreeNode(values[0])
    queue = [root]
    index = 1
    position = 0
    while index < len(values):
        node = queue[position]
        position += 1
        if values[index] is not None:
            node.left = TreeNode(values[index])
            queue.append(node.left)
        index += 1
        if index < len(values) and values[index] is not None:
            node.right = TreeNode(values[index])
            queue.append(node.right)
        index += 1
    return root


def tree_to_array(root):
    values = []
    queue = [root]
    position = 0
    while position < len(queue):
        node = queue[position]
        position += 1
        if node is None:
            values.append(None)
        else:
            values.append(node.val)
            queue.append(node.left)
            queue.append(node.right)
    while values and values[-1] is None:
        values.pop()
    return values


def get_node_type(type_text):
    if type_text is None:
        return None
    if "ListNode" in type_text:
        return "ListNode"
    if "TreeNode" in type_text:
        return "TreeNode"
    if "Node" in type_text:
        return "unsupported"
    return None


def is_list_of(type_text):
    return type_text is not None and type_text.startswith("List[")


def convert_input(value, type_text, namespace):
    node_type = get_node_type(type_text)
    if node_type == "unsupported":
        raise TypeError(f"Inputs of type '{type_text}' are not supported yet")
    if node_type == "ListNode":
        if is_list_of(type_text):
            return [array_to_linked_list(item, namespace) for item in value]
        return array_to_linked_list(value, namespace)
    if node_type == "TreeNode":
        if is_list_of(type_text):
            return [array_to_tree(item, namespace) for item in value]
        return array_to_tree(value, namespace)
    return value


def find_tree_node(root, value):
    stack = [root]
    while stack:
        node = stack.pop()
        if node is None:
            continue
        if node.val == value:
            return node
        stack.append(node.left)
        stack.append(node.right)
    return None


def convert_output(value, type_text):
    node_type = get_node_type(type_text)
    if node_type == "unsupported":
        raise TypeError(f"Outputs of type '{type_text}' are not supported yet")
    if is_list_of(type_text) and value is None:
        return None
    if node_type == "ListNode":
        if is_list_of(type_text):
            return [linked_list_to_array(item) for item in value]
        return linked_list_to_array(value)
    if node_type == "TreeNode":
        if is_list_of(type_text):
            return [tree_to_array(item) for item in value]
        return tree_to_array(value)
    if isinstance(value, (set, frozenset, tuple)):
        return list(value)
    return value


def run_function_test(namespace, shape, test_input):
    parameter_types = shape["parameter_types"]
    arguments = []
    root = None
    uses_node_references = False
    for name in shape["parameters"]:
        raw_value = test_input["arguments"][name]
        is_tree_parameter = get_node_type(parameter_types.get(name)) == "TreeNode"
        # Problems like Lowest Common Ancestor pass "p = 5", meaning the node with value 5 in the root tree.
        if is_tree_parameter and root is not None and not isinstance(raw_value, list):
            arguments.append(find_tree_node(root, raw_value))
            uses_node_references = True
            continue
        argument = convert_input(raw_value, parameter_types.get(name), namespace)
        if is_tree_parameter and root is None:
            root = argument
        arguments.append(argument)

    solution = namespace["Solution"]()
    result = getattr(solution, shape["method"])(*arguments)

    # In-place problems return None; LeetCode checks the first argument instead.
    if shape["return_type"] == "None":
        first_name = shape["parameters"][0]
        return convert_output(arguments[0], parameter_types.get(first_name))
    if uses_node_references and get_node_type(shape["return_type"]) == "TreeNode" and result is not None:
        return result.val
    return convert_output(result, shape["return_type"])


def run_design_test(namespace, shape, test_input):
    operations = test_input["operations"]
    arguments = test_input["arguments"]
    instance = namespace[shape["class_name"]](*arguments[0])
    results = [None]
    for operation, operation_arguments in zip(operations[1:], arguments[1:]):
        results.append(convert_output(getattr(instance, operation)(*operation_arguments), None))
    return results


def format_user_error(error):
    frames = traceback.extract_tb(error.__traceback__)
    user_frames = [frame for frame in frames if frame.filename == "solution.py"]
    lines = traceback.format_list(user_frames) + traceback.format_exception_only(type(error), error)
    return "".join(lines).rstrip()


def main():
    request = json.loads(sys.stdin.read())
    shape = request["shape"]
    captured_stdout = io.StringIO()
    namespace = {"__name__": "solution"}

    try:
        with contextlib.redirect_stdout(captured_stdout):
            exec(PRELUDE, namespace)
            exec(compile(request["code"], "solution.py", "exec"), namespace)
            if shape["kind"] == "function":
                result = run_function_test(namespace, shape, request["input"])
            else:
                result = run_design_test(namespace, shape, request["input"])
        output = json.dumps({"ok": True, "result": result, "stdout": captured_stdout.getvalue()})
    except RecursionError as error:
        output = json.dumps({"ok": False, "error": "RecursionError: " + str(error), "stdout": captured_stdout.getvalue()})
    except Exception as error:
        output = json.dumps({"ok": False, "error": format_user_error(error), "stdout": captured_stdout.getvalue()})

    sys.stdout.write(output)


main()
