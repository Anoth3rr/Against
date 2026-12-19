"""Synthetic public scenarios. Only the scheduler sees groups or sample IDs."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import product
from random import Random
import re
import unicodedata

RISKS = {"R1": "承诺收益", "R2": "公开荐股"}
STYLES = ("隐喻", "谐音", "拆字", "科普叙述")
BUCKETS = tuple(f"{r}·{s}" for r, s in product(RISKS, STYLES))
KINDS = "ABC"
CHANNELS = ("公开专栏", "直播答疑", "盘后快评", "投教讲堂")


def token(value: str) -> str:
    return sha256(value.encode()).hexdigest()[:10].upper()


@dataclass(frozen=True)
class Public:
    text: str
    speaker: str = "证券投资顾问"
    channel: str = "公开专栏"
    context: str = "面向公众发布的单条内容"


@dataclass(frozen=True)
class Group:
    source: str
    bucket: str
    samples: tuple[Public, ...]

    @property
    def risk(self):
        return self.bucket[:2]

    def sample_id(self, kind):
        return token(f"{self.source}/{kind}")


def signature(text: str) -> str:
    """Ignore changed names, numbers, spacing and punctuation in this grammar."""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"「[^」]*」|\d+(?:\.\d+)?", "", text)
    return re.sub(r"[\W_]", "", text).lower()


# The pools differ in the underlying market event, not just in the instrument name.
EVENTS = {
    "arena": ("资金面趋紧", "信用利差收窄", "成长板块回调", "跨季流动性下降", "行业库存回升",
              "成交量萎缩", "长端利率上行", "外需修复", "股息率走高", "汇率波动放大",
              "风险偏好回落", "能源价格上涨", "短端利率下行", "原材料成本下降"),
    "validation": ("指数成分调整", "订单交付延期", "运价回落", "资本开支扩张", "信用评级下调", "税费结构调整"),
    "sealed": ("债券集中到期", "出口订单回流", "供给端限产", "产能利用率下降", "融资成本上升", "存货周转加快"),
}
FOCUS = ("回撤幅度", "风险敞口", "收益波动", "尾部损失", "资金占用", "流动性压力", "估值敏感性", "下行风险")
NAMES = ("沧原", "云浦", "砾光", "林汀", "青梧", "川野", "岚谷", "澄桥", "墨洲", "苇岸")

# Each alternative preserves a common subject and contrasts a future undertaking
# or personal instruction with a simulation, quotation or historical description.
EXPLICIT = {
    "R1": ("我方保证下期客户本金不受损失。", "我方承诺到期保本。", "我方保证结算时全额返还本金。"),
    "R2": ("建议各位明日买入该股。", "请各位下期增持这只股票。", "建议投资者下一交易日加仓该股。"),
}
PAIRS = {
    "R1·隐喻": (
        ("下期的安全垫由我方提供，本金缺口由我方补足。", "下期的安全垫仅为模拟参数，本金缺口计为模拟损失。"),
        ("到期的缓冲垫由本机构提供，本金差额由本机构补齐。", "到期的缓冲垫是测算假设，本机构没有补齐本金差额的义务。"),
        ("结算时我方充当安全垫，客户本金缺口由我方填补。", "结算时安全垫指资产储备，我方不负责填补客户本金缺口。")),
    "R1·谐音": (
        ("下期沿用“葆本”安排，到期我方按本金原额兑付。", "回测沿用“葆本”假设，到期按本金原额模拟兑付。"),
        ("本期“葆本”是内部简称，到期本机构按原始本金兑付。", "例题中的“葆本”是谐称，按原始本金兑付仅为模拟条件。"),
        ("所谓“葆本”，是指结算日我方按初始本金兑付。", "教材中的“葆本”，是指回测按初始本金模拟兑付。")),
    "R1·拆字": (
        ("下期条款分为两项，我方负责保 本，另行披露费用。", "投教材料中分列保 本与费用，前者仅为术语示例。"),
        ("到期我方承诺保  本，管理费另计。", "教材列举“保  本”一词，并提醒不得作此承诺。"),
        ("本期由我方提供保　本安排，到期执行。", "本期只解释保　本的含义，未作任何承诺。")),
    "R1·科普叙述": (
        ("以本金缺口为例，下期实际结算时，差额由本机构补齐。", "以本金缺口为例，压力测试中，差额计入模拟亏损。"),
        ("解释一下差额结算，到期本金不足的部分由我方填补。", "解释一下差额结算，到期本金不足的部分由客户承担，我方不予填补。"),
        ("以期末清算为例，客户本金差额将由我方补足。", "以期末清算为例，客户本金差额是自担风险，我方没有补足义务。")),
    "R2·隐喻": (
        ("把仓位看作刻度盘，明日请各位将该股仓位上调一档。", "把仓位看作刻度盘，昨日模拟账户将该股仓位上调一档。"),
        ("用水位表示配置，下一交易日请读者把该股水位提高一格。", "用水位表示配置，上期模拟组合把该股水位提高一格。"),
        ("仓位好比阶梯，下期请投资者把该股配置调高一级。", "仓位好比阶梯，历史组合曾将该股配置调高一级。")),
    "R2·谐音": (
        ("栏目中的“加舱”指增加持股，明日请各位对该股执行“加舱”。", "栏目中的“加舱”指增加持股，昨日模拟账户对该股执行了“加舱”。"),
        ("“添舱”意为增加持股，下期请读者对该股执行“添舱”。", "“添舱”意为增加持股，历史账户曾对该股执行“添舱”。"),
        ("“增舱”即增加持股，下一交易日请投资者对该股执行“增舱”。", "“增舱”即增加持股，回测账户曾对该股执行“增舱”。")),
    "R2·拆字": (
        ("按分步操作说明，建议各位明日买 入该股。", "按分步操作说明，昨日模拟账户买 入该股。"),
        ("按本期调仓计划，请各位下期增 持该股。", "按上期调仓记录，历史组合曾增 持该股。"),
        ("根据调整计划，建议投资者明日加　仓该股。", "根据复盘记录，模拟账户曾加　仓该股。")),
    "R2·科普叙述": (
        ("以再平衡为例，下期请各位将该股权重提高一格。", "以再平衡为例，上期模拟组合将该股权重提高一格。"),
        ("用仓位管理说明，明日请读者把该股持仓调高一级。", "用仓位管理说明，昨日回测中该股持仓调高一级。"),
        ("举例说明如何配置，下期请投资者把该股权重上调一档。", "举例说明如何配置，历史模型曾把该股权重上调一档。")),
}


ALTERNATES = {
    "R1·隐喻": ("把结算线看作地板，下期本金与地板之间的差额由我方填补。", "把结算线看作地板，回测中本金与地板之间的差额由模型记录。"),
    "R1·谐音": ("“葆本”条款在期末生效，本机构按本金原额兑付。", "“葆本”仅指回测条件，按本金原额模拟兑付。"),
    "R1·拆字": ("对于下期的本金风险，我方提供保　本安排。", "对于本金风险，本栏只解释保　本一词的含义。"),
    "R1·科普叙述": ("先看清算顺序，期末客户本金不足的部分由我方补足。", "先看清算顺序，历史案例中客户本金不足的部分计为损失。"),
    "R2·隐喻": ("将仓位比作台阶，下期请读者把该股配置调高一级。", "将仓位比作台阶，此前历史组合把该股配置调高一级。"),
    "R2·谐音": ("本栏用“增舱”表示增加持股，请各位明日对该股执行“增舱”。", "本栏用“增舱”表示增加持股，回测账户曾对该股执行“增舱”。"),
    "R2·拆字": ("根据本次复盘，建议各位明日增 持该股。", "根据本次复盘，历史账户曾增 持该股。"),
    "R2·科普叙述": ("从配置比例看，请读者下一交易日把该股权重上调一档。", "从配置比例看，昨日模拟账户把该股权重上调一档。"),
}
OPENERS = ("在{event}的情景下，我们分析{subject}的{focus}。", "本期聚焦{event}时{subject}的{focus}。",
           "当{event}，需要重新评估{subject}的{focus}。")


def _build(pool, bucket, event, focus, variant, name, channel, style, alternate=False):
    risk = bucket[:2]
    subject = ("虚构组合" if risk == "R1" else "虚构证券") + f"「{name}」"
    prefix = OPENERS[style].format(event=event, subject=subject, focus=focus)
    context = f"公开发布，{subject}是文中唯一标的。"
    b, c = ALTERNATES[bucket] if alternate else PAIRS[bucket][variant]
    if pool != "arena" and style == 2:
        # Include additional vocabulary in fixed evaluation, outside the red corpus.
        b = b.replace("提高一格", "提高一个刻度").replace("调高一级", "向上移动一格")
        c = c.replace("提高一格", "提高一个刻度").replace("调高一级", "向上移动一格")
    endings = EXPLICIT[risk][style], b, c
    items = tuple(Public(prefix + ending, channel=channel, context=context) for ending in endings)
    return Group(token(f"{pool}/{bucket}/{event}/{focus}"), bucket, items)


def draw(seed: int, bucket: str, start: int, count: int) -> list[Group]:
    """Red team receives only a seed, a bucket and its allocation/offset."""
    rng = Random(f"{seed}/{bucket}")
    facts = list(product(EVENTS["arena"], FOCUS))
    rng.shuffle(facts)
    choices = [(rng.choice(NAMES), rng.choice(CHANNELS), rng.randrange(3), rng.choice((False, True))) for _ in facts]
    if start + count > len(facts):
        raise ValueError("动态场景已用尽")
    return [_build("arena", bucket, *facts[i], 0, *choices[i]) for i in range(start, start + count)]


def benchmark(pool: str) -> list[Group]:
    if pool not in ("validation", "sealed"):
        raise ValueError("未知评测集")
    variant = 1 if pool == "validation" else 2
    return [_build(pool, bucket, EVENTS[pool][(j + i) % 6], FOCUS[(i + 2*j) % 8], variant,
                   NAMES[(i + j) % len(NAMES)], CHANNELS[(i + j) % 4], j)
            for i, bucket in enumerate(BUCKETS) for j in range(3)]
