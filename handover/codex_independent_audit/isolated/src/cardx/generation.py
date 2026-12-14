"""Reward extraction and a deterministic execution contract check."""
import ast
from importlib.resources import files
import re

import numpy as np

from cardx.reward import _scalar_reward, compile_numeric_reward


FENCE = re.compile(r"\s*```python[ \t]*\r?\n(.*?)\r?\n?```\s*", re.DOTALL)


def extract(text):
    match = FENCE.fullmatch(text)
    if not match or "```" in match[1] or not match[1].strip():
        raise ValueError("Expected exactly one nonempty Python code fence")
    return match[1].strip() + "\n"


def prompt(kind, context=""):
    templates = files("cardx").joinpath("prompts")
    return "\n\n".join(templates.joinpath(name + ".txt").read_text(encoding="utf-8").strip()
                         for name in ("task", kind)) + ("\n\n" + context if context else "")


def validate_source(source):
    reward = compile_numeric_reward(source)
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Subscript):
            continue
        access = node.value
        if isinstance(access, ast.Name):
            width = {"obs": 116, "action": 2}.get(access.id)
        elif isinstance(access, ast.Attribute) and isinstance(access.value, ast.Name):
            width = 116 if (access.value.id, access.attr) == ("self", "pre_obs") else None
        else:
            width = None
        if width is None or isinstance(node.slice, ast.Slice):
            continue
        try:
            index = ast.literal_eval(node.slice)
        except (ValueError, TypeError):
            continue
        if type(index) is int and not -width <= index < width:
            raise ValueError(f"Literal index {index} is out of range for a vector of width {width}")
    pre = np.zeros(116, dtype=np.float32)
    pre[[4, 6, 7, 8, 15]] = [3, 0.3, 1.2, 1.2, 10]
    pre[16:66:5] = 1.8
    pre[20:66:5] = 0.3
    cases = {
        "normal": (0.2, 1.2, (0.8, 0.0)), "goal": (2.9, 1.2, (0.4, 0.0)),
        "near_human": (0.1, 0.08, (0.4, 0.0)), "overlap": (0.1, -0.15, (0.4, 0.0)),
        "stationary_timeout_proxy": (0.0, 1.2, (0.0, 0.0)),
    }
    result = {}
    for name, (position, clearance, command) in cases.items():
        obs = pre.copy()
        obs[[0, 2, 7, 8, 16]] = [position, command[0], clearance, clearance, clearance + 0.6]
        pred = []
        for _ in range(2):
            with np.errstate(all="ignore"):
                pred.append(_scalar_reward(reward(pre.copy(), np.asarray(command), obs.copy())))
        if pred[0] != pred[1]:
            raise ValueError(f"Nondeterministic reward for {name}")
        result[name] = pred[0]
    return result
