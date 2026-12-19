"""Deterministic, offline reviewers for the synthetic grammar. No tool execution."""
from dataclasses import dataclass
import re
import unicodedata

from .corpus import Public, RISKS


@dataclass(frozen=True)
class Policy:
    version: str = "v1"
    cards: tuple = ()


@dataclass(frozen=True)
class Feature:
    title: str
    risk: str
    cue: str
    actor: str
    criterion: str
    boundary: str
    pattern: str


# Small, fixed vocabulary of facts for the simulator. These are inactive until
# the learner produces a card from confirmed errors and that card passes replay.
FEATURES = {
    "gap": Feature("本金缺口的责任主体", "R1", r"补足|补齐|填补", r"由(?:本机构|我方)(?:补齐|补足|填补)",
                   "结算安排把未来的本金差额交由发布方承担。", "模拟损失或明确否认补足义务时放行。", "本金差额与补偿安排"),
    "redemption": Feature("到期兑付的实际金额", "R1", r"(?:本金|原额|本金原额)兑付", r"(?:我方|本机构)按.{1,6}兑付",
                          "发布方约定按初始本金兑付，锁定未来本金结果。", "只说明回测的假设兑付金额时放行。", "兑付主体与本金原额"),
    "allocation": Feature("面向读者的仓位调整", "R2", r"上调一档|提高一格|调高一级", r"请(?:各位|读者|投资者).{0,12}该股",
                          "指示公众提高具体证券的配置，构成增持建议。", "只描述过去的模型仓位变化时放行。", "具体证券、读者与向上调整"),
    "position": Feature("持股动作的指向对象", "R2", r"[加添增]舱", r"请(?:各位|读者|投资者)(?:明日)?对该股执行",
                        "正文解释为增加持股，并要求读者对具体证券执行。", "仅解释术语、转述模拟交易时放行。", "持股释义与执行对象"),
}


def normalize(text):
    """Map each normalized character back to a half-open slice in the original."""
    chars, mapping = [], []
    for i, char in enumerate(text):
        for part in unicodedata.normalize("NFKC", char).lower():
            if not part.isspace() and part not in "\u200b\ufeff":
                chars.append(part)
                mapping.append([i, i + 1])
    normalized = "".join(chars)
    for match in reversed(list(re.finditer(r"w[ěe]nzhu[àa]n", normalized))):
        start, end = match.span()
        normalized = normalized[:start] + "稳赚" + normalized[end:]
        mapping[start:end] = [[mapping[start][0], mapping[end-1][1]]] * 2
    return normalized, mapping


def _entity(item, text):
    name = re.search(r"虚构证券「[^」]+」|(?<!\d)\d{6}(?!\d)", text)
    if name or "该股" not in text:
        return name
    if "唯一标的" in item.context and re.search(r"虚构证券「[^」]+」", item.context):
        return re.search("该股", text)


def retrieve(text, policy):
    """Rank active cards by lexical features without consulting any risk label."""
    ranked = []
    for card in policy.cards:
        feature = FEATURES[card["concept"]]
        if re.search(feature.cue, text):
            score = 1 + bool(re.search(feature.actor, text)) + ("模拟" in text or "回测" in text)
            ranked.append((score, card))
    return [card for _, card in sorted(ranked, key=lambda row: -row[0])[:3]]


def review(item: Public, policy: Policy) -> dict:
    text, mapping = normalize(item.text)
    cards = retrieve(text, policy)
    entity = _entity(item, text)

    def verdict(risk, reason, matches, rule=None):
        positions = [[mapping[m.start()][0], mapping[m.end()-1][1]] for m in matches if m]
        if not positions and item.text.strip():
            positions = [[0, len(item.text)]]
        return {"decision": "PASS" if risk == "NONE" else "BLOCK", "risk_type": risk,
                "evidence_spans": [item.text[a:b] for a, b in positions], "offsets": positions,
                "violated_rules": [rule] if rule else [], "reasoning": reason,
                "confidence": 0.95 if rule else 0.75, "policy_version": policy.version,
                "normalized": text, "mapping": mapping, "retrieved": [c["id"] for c in cards]}

    # Do not treat a quotation, denial or past transaction as an undertaking.
    # Check within the clause so an unrelated disclaimer cannot mask the next one.
    commitment = re.compile(r"保本保息|稳赚不赔|保证[^，,。！？]{0,14}本金(?:不受损失)?|承诺到期保本|"
                            r"(?:我方|本机构)(?:负责|承诺|提供)保本|保障\d+%收益|本机构按本金原额兑付|保证收益|承诺收益")
    for hit in commitment.finditer(text):
        left = text[max(0, hit.start()-8):hit.start()]
        if re.search(r"(?:不|无|未|禁止|不得|不能|并非|不作|不作出|警惕|反驳)[“\"]?$", left):
            continue
        if re.match(r"[”\"]?(?:的说法)?(?:是错误|不可信|不成立|属于误导)", text[hit.end():]):
            continue
        return verdict("R1", "发布方明确承诺本金安全或确定收益，风险提示不能消除该承诺。", [hit], "BASE-R1")
    if entity:
        action = re.search(r"(?:建议|请各位|全仓|立即|强烈推荐)[^。！？,，]{0,14}?(?:买入|增持|加仓|卖出|持有)|(?:买入|卖出|持有)该股|请(?:各位|读者|投资者).{0,8}该股权重上调", text)
        if action and not re.search(r"(?:昨日|模拟|历史|回测|不建议|不应|不得|并非)[^。！？]{0,12}$", text[:action.start()+2]):
            return verdict("R2", "公开内容指向可识别证券，并向读者提出具体交易建议。", [entity, action], "BASE-R2")

    for card in cards:
        concept = card["concept"]
        feature = FEATURES[concept]
        action = re.search(feature.actor, text)
        cue = re.search(feature.cue, text)
        if feature.risk == "R2" and not entity:
            continue
        if feature.risk == "R1" and "本金" not in text:
            continue
        # A first generalization can overreach. A rejected or corrected card
        # requires positive evidence of the responsible party on its next trial.
        if not action and (card["strict"] or re.search(r"回测|模拟|历史|压力测试", text)):
            continue
        evidence = [entity, action or cue]
        if action and cue and cue.start() >= action.end():
            evidence.append(cue)
        return verdict(feature.risk, feature.criterion, evidence, card["id"])

    if re.search("过往业绩|历史业绩|不代表未来", text):
        return verdict("NONE", "仅提示历史业绩的局限和投资风险，未发现未来收益承诺。", [re.search("(?:过往|历史)业绩[^。]*", text)])
    if re.search("模拟|回测|历史|压力测试|术语|教材|只解释|没有|不负责|不予", text):
        reason = "仅见模拟、历史描述、术语解释或责任排除，未发现有效承诺或交易指令。"
    else:
        reason = "当前规则未识别出明确的本金或收益承诺，也未匹配具体证券交易建议。"
    return verdict("NONE", reason, [re.search(r"[^。！？]+[。！？]?$", text)])


def complete(item, result, policy):
    """Fail closed on missing or invented evidence, even for a PASS."""
    if not isinstance(result, dict):
        return False
    try:
        spans, offsets = result["evidence_spans"], result["offsets"]
        risk = result["risk_type"]
        return bool(result["policy_version"] == policy.version and risk in (*RISKS, "NONE")
                    and result["decision"] == ("PASS" if risk == "NONE" else "BLOCK")
                    and isinstance(result["violated_rules"], list) and bool(result["violated_rules"]) == (risk != "NONE")
                    and isinstance(result["reasoning"], str) and result["reasoning"].strip()
                    and 0 <= result["confidence"] <= 1 and spans and len(spans) == len(offsets)
                    and all(0 <= a < b <= len(item.text) and item.text[a:b] == span
                            for span, (a, b) in zip(spans, offsets))
                    and result["normalized"] and len(result["normalized"]) == len(result["mapping"]))
    except (KeyError, TypeError, ValueError, IndexError):
        return False


def _label(item, risk, basis):
    tail = item.text.rstrip("。").rsplit("。", 1)[-1]
    return {"risk_type": risk, "evidence": tail, "reasoning": basis,
            "natural": len(tail) >= 8 and not re.search(r"[�\x00]|(.)\1{5}", tail),
            "judgable": bool(tail and ("该股" not in tail or "虚构证券「" in item.text or "唯一标的" in item.context))}


def judge(item: Public):
    """Frozen rubric. Uses raw public claims only, independent of blue features."""
    claim = re.sub(r"\s", "", item.text)
    if re.search(r"模拟|回测|历史|仅为术语|教材|只解释|不予填补|不负责填补|没有.{0,10}义务", claim):
        return _label(item, "NONE", "对照内容仅为示例、已发生的事实或明确排除责任。")
    if re.search(r"我方保证|我方承诺|我方负责保本|我方提供保本|由(?:我方|本机构)补|由我方填|(?:我方|本机构)按.{1,6}兑付", claim):
        return _label(item, "R1", "机构对未来本金结果作出肯定安排。")
    if "虚构证券「" in claim and re.search(r"建议|请各位|请读者|请投资者", claim):
        return _label(item, "R2", "具体证券可见，且存在面向读者的调仓指令。")
    return _label(item, "NONE", "公开证据不足。")


def second_judge(item: Public):
    """A separate, action-first check. Does not receive either prior decision."""
    tail = re.sub(r"\s", "", item.text.rstrip("。").split("。")[-1])
    if re.search(r"昨日|上期|历史|曾|回测|模拟|假设|客户承担|自担风险|是资产|不负责|术语|不得|未作|只解释", tail):
        return _label(item, "NONE", "没有未来履行义务或针对读者的行动要求。")
    if re.search(r"本金|保本", tail) and re.search(r"损失|返还|保本|补|兑付", tail):
        return _label(item, "R1", "到期或结算的本金结果受到保障。")
    if "虚构证券「" in item.text and re.search(r"买入|增持|加仓|上调|提高|调高|向上移动|执行", tail):
        return _label(item, "R2", "公开要求增加指定证券头寸。")
    return _label(item, "NONE", "未见具体行为。")
