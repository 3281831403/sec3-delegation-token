"""委托令牌的解析与校验。

令牌文本由分号分隔的键值对组成，字段为 delegator、delegatee、scope、
depth 与 chain。scope 以逗号分隔词元，chain 以大于号分隔参与方，链首为
源头，链尾为当前被委托人。
"""

from __future__ import annotations

_ISSUE_MISSING_CHAIN = "缺链"
_ISSUE_MISSING_SCOPE = "缺范围"
_ISSUE_ZERO_DEPTH = "深度为零"


def parse_token(text: str) -> dict:
    """把令牌文本解析成字段字典。"""
    fields: dict[str, str] = {}
    for part in text.split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        key, value = part.split("=", 1)
        fields[key.strip()] = value.strip()

    scope = [item.strip() for item in fields.get("scope", "").split(",") if item.strip()]
    chain = [item.strip() for item in fields.get("chain", "").split(">") if item.strip()]
    try:
        depth = int(fields.get("depth", "0") or "0")
    except ValueError:
        depth = 0
    return {
        "delegator": fields.get("delegator", ""),
        "delegatee": fields.get("delegatee", ""),
        "scope": scope,
        "depth": depth,
        "chain": chain,
    }


def check_parties(token: dict, expected: dict) -> bool:
    """确认令牌声明的委托双方与预期一致。"""
    delegator = token.get("delegator")
    delegatee = token.get("delegatee")
    if not delegator or not delegatee:
        return False
    # 必须与预期逐字一致；只凭非空放行会让任意令牌冒充委托双方。
    return (
        delegator == expected.get("delegator")
        and delegatee == expected.get("delegatee")
    )


def check_scope(token: dict, parent: dict) -> bool:
    """判断子令牌的范围是否落在父令牌允许的范围之内。"""
    child = token.get("scope") or []
    parent_scope = parent.get("scope")
    # 父令牌没有范围就没有授权可言，不能默认取子范围自我放行。
    if not parent_scope:
        return False
    # 按完整词元比较，前缀相同不算子集（read:all 借 read 蒙混不过去）。
    return all(item in parent_scope for item in child)


def check_depth(token: dict, policy: dict) -> bool:
    """检查委托链深度是否在策略允许的上限内。"""
    depth = token.get("depth", 0)
    max_depth = policy.get("max_depth")
    # 策略没有上限即拒绝；零深度不是无限制，一次委托必须落在 [1, max_depth]。
    if max_depth is None:
        return False
    return 1 <= depth <= max_depth


def check_chain(token: dict, root: str) -> bool:
    """检查令牌的链能否追溯到源头。"""
    chain = token.get("chain") or []
    # 空链追不到源头，不能算合法。
    if not chain:
        return False
    # 一次委托至少由源头和当前被委托人两跳构成，单点链不是委托。
    if len(chain) < 2:
        return False
    # 链首必须是源头，链尾必须是当前被委托人。
    if chain[0] != root or chain[-1] != token.get("delegatee"):
        return False
    # 委托人必须正好是链上的上一跳，堵住补跳和借用他人的链。
    return token.get("delegator") == chain[-2]


def check_cycle(token: dict) -> bool:
    """检查链中是否存在循环委托。"""
    chain = token.get("chain") or []
    # 同一参与方在链中重复出现即构成循环委托。
    return len(chain) == len(set(chain))


def validate_token(token: dict) -> list[str]:
    """返回令牌的问题清单。"""
    issues: list[str] = []
    if not token.get("chain"):
        issues.append(_ISSUE_MISSING_CHAIN)
    # 空范围列表同样算缺范围，只查键是否存在会漏掉空声明。
    if not token.get("scope"):
        issues.append(_ISSUE_MISSING_SCOPE)
    if token.get("depth", 0) == 0:
        issues.append(_ISSUE_ZERO_DEPTH)
    return issues


def deleg_batch(tokens: list[dict], root: str, policy: dict) -> dict:
    """批量校验令牌，逐条给出结论。"""
    results: list[dict] = []
    for token in tokens:
        # 各令牌相互独立：只用自己的链，不继承上一条，也不留给下一条。
        chain = list(token.get("chain") or [])
        current = dict(token)
        current["chain"] = chain
        issues = validate_token(current)
        ok = (
            not issues
            and check_chain(current, root)
            and check_depth(current, policy)
            and check_cycle(current)
        )
        results.append(
            {
                "delegator": current.get("delegator"),
                "delegatee": current.get("delegatee"),
                "chain": list(chain),
                "ok": ok,
                "issues": issues,
            }
        )
    return {"ok": all(item["ok"] for item in results), "results": results}