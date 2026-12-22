"""「积分商城 · 入场播报」的静态守卫（用户 2026-12-17 定稿方案）。

覆盖：
  · 商品购买：5000 积分一次性买断，写 shop/intro、shop/introTxt、shop/introV 后落盘；
  · 存取：缺 key 即未购买、空串即不播；保存 / 清空 / 预览的接线；
  · 校验：空文本拒绝、20 字上限（颜色标签不计入）、字符白名单、禁用词；
  · 颜色门控：同时拥有【彩色名称】才允许颜色标签，未购静默去色，渲染时二次校验；
  · 说书人：与普通玩家同一套入口 / 价格 / 权益，不被队列过滤；
  · 队列：p=1..13 有效玩家、排除退出与被黑名单踢出者；主 tick 每 0.5 秒一条；
  · 时机：BOTC_Init 末尾、BOTC_BanCheck() 返回之后；同一地图第二局不重播；
  · 清日志 / 选板页关闭时剩余队列丢弃，不补播；
  · 防冒名：行首【入场】系统写死，正文禁止【】、@@、玩家N、说书人、连续 ----；
  · 彩名标签自动闭合（2026-12-22）：只写 `<c val="RRGGBB">`、省略 `</c>` 时接受，
    保存 / 预览 / 播报前按开标签出现顺序栈式补齐，已闭合的正文原样保留，
    非法 hex、多余 `</c>` 与其它 `<…>` 仍然拒绝。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace
from galaxy_lite import run_function_body

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

ALLOWED_PUNCT = "，。！？、；：…—～·（）《》"
HEX_CHARS = set("0123456789abcdefABCDEF")


def load() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def function_body(source: str, name: str) -> str:
    """函数体（已去掉注释与字符串），做代码结构断言。"""
    clean = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing >= 0:
            return clean[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def function_body_raw(source: str, name: str) -> str:
    """函数体原文（保留中文文案），做字符串 / 文案断言。"""
    clean = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing >= 0:
            return source[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def strip_comments(text: str) -> str:
    """去掉 // 与 /* */ 注释，但保留字符串字面量（galaxy_lite 要执行真实源码）。"""
    out: list[str] = []
    i = 0
    n = len(text)
    in_string = False
    while i < n:
        char = text[i]
        following = text[i + 1] if i + 1 < n else ""
        if in_string:
            out.append(char)
            if char == "\\" and following:
                out.append(following)
                i += 2
                continue
            if char == '"':
                in_string = False
            i += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            i += 1
            continue
        if char == "/" and following == "/":
            while i < n and text[i] not in "\r\n":
                i += 1
            continue
        if char == "/" and following == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(char)
        i += 1
    return "".join(out)


def executable_body(source: str, name: str) -> str:
    """函数体原文只去注释（保留字符串与中文），供 galaxy_lite 执行。"""
    clean = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing >= 0:
            return strip_comments(source[opening + 1 : closing])
    raise AssertionError(f"脚本里找不到函数 {name}()")


def as_byte_view(text: str) -> str:
    """Galaxy 的 StringLength / StringSub 按字节计，这里一个字节当一个字符喂给解释器。"""
    return text.encode("utf-8").decode("latin-1")


def from_byte_view(text: str) -> str:
    return text.encode("latin-1").decode("utf-8")


class ShopIntroPurchaseTests(unittest.TestCase):
    """购买、存储 key 与同价同权益。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load()

    def test_purchase_price_is_5000(self) -> None:
        body = function_body(self.text, "BOTC_ShopBuyIntro")
        self.assertIn("pt < 5000", body)
        self.assertIn("BOTC_StatsPointAdd(bk, -5000);", body)
        self.assertIn("g_statSnapPt[p] = g_statSnapPt[p] - 5000;", body)

    def test_purchase_writes_three_bank_keys_and_saves(self) -> None:
        raw = function_body_raw(self.text, "BOTC_ShopBuyIntro")
        self.assertIn('BankValueSetFromInt(bk, "shop", "intro", 1);', raw)
        self.assertIn('BankValueSetFromString(bk, "shop", "introTxt", "");', raw)
        self.assertIn('BankValueSetFromInt(bk, "shop", "introV", 1);', raw)
        self.assertIn("BankSave(bk);", raw)

    def test_purchase_is_one_time(self) -> None:
        body = function_body(self.text, "BOTC_ShopBuyIntro")
        raw = function_body_raw(self.text, "BOTC_ShopBuyIntro")
        self.assertIn("if (BOTC_ShopHasIntro(p))", body)
        self.assertIn("无需重复购买", raw)

    def test_purchase_insufficient_points_uses_same_stage_routing(self) -> None:
        body = function_body(self.text, "BOTC_ShopBuyIntro")
        raw = function_body_raw(self.text, "BOTC_ShopBuyIntro")
        self.assertIn("if (BOTC_PmOff())", body)
        self.assertIn("BOTC_PubAnnounce(", body)
        self.assertIn("BOTC_PmStoreRaw(", body)
        self.assertIn("积分不足 5000", raw)

    def test_teller_and_player_share_same_purchase_path(self) -> None:
        for name in ("BOTC_ShopBuyIntro", "BOTC_ShopHasIntro", "BOTC_ShopIntroSave", "BOTC_ShopIntroClear"):
            body = function_body(self.text, name)
            self.assertNotIn("g_teller", body, f"{name}() 不应区分说书人与普通玩家")
            self.assertIn("p > 13", body, f"{name}() 必须覆盖全部物理座位 1..13")

    def test_click_dispatch_wires_panel_controls(self) -> None:
        body = function_body(self.text, "BOTC_ClickDo")
        for control, handler in (
            ("g_shopIntroBuy", "BOTC_ShopBuyIntro(p);"),
            ("g_shopIntroSave", "BOTC_ShopIntroSave(p);"),
            ("g_shopIntroPreview", "BOTC_ShopIntroPreview(p);"),
            ("g_shopIntroClear", "BOTC_ShopIntroClear(p);"),
        ):
            self.assertIn(f"c == {control}[p]", body)
            self.assertIn(handler, body)


class ShopIntroStorageTests(unittest.TestCase):
    """账号级存取：缺 key 未购买、空串不播。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load()

    def test_ownership_reads_shop_intro(self) -> None:
        raw = function_body_raw(self.text, "BOTC_ShopHasIntro")
        self.assertIn('BankKeyExists(bk, "shop", "intro")', raw)
        self.assertIn('BankValueGetAsInt(bk, "shop", "intro") == 1', raw)

    def test_text_reads_shop_introtxt(self) -> None:
        raw = function_body_raw(self.text, "BOTC_ShopIntroText")
        self.assertIn('BankKeyExists(bk, "shop", "introTxt")', raw)
        self.assertIn('BankValueGetAsString(bk, "shop", "introTxt")', raw)
        self.assertIn('return "";', raw)

    def test_save_writes_text_and_version(self) -> None:
        raw = function_body_raw(self.text, "BOTC_ShopIntroSave")
        self.assertIn('BankValueSetFromString(bk, "shop", "introTxt", s);', raw)
        self.assertIn('BankValueSetFromInt(bk, "shop", "introV", 1);', raw)
        self.assertIn("BankSave(bk);", raw)
        self.assertIn("下一局进图时播报", raw)

    def test_save_rejects_empty_text(self) -> None:
        raw = function_body_raw(self.text, "BOTC_ShopIntroSave")
        self.assertIn('if (StringLength(s) <= 0)', raw)
        self.assertIn("入场播报不能为空；如需停止播报请点【清空】。", raw)

    def test_clear_writes_empty_string_and_keeps_purchase(self) -> None:
        raw = function_body_raw(self.text, "BOTC_ShopIntroClear")
        self.assertIn('BankValueSetFromString(bk, "shop", "introTxt", "");', raw)
        self.assertIn("BankSave(bk);", raw)
        self.assertNotIn('"intro", 0', raw)
        self.assertIn("已购买状态保留", raw)

    def test_open_echoes_saved_text_into_edit_box(self) -> None:
        body = function_body(self.text, "BOTC_ShopOpen")
        self.assertIn("libNtve_gf_SetDialogItemEditorValue(g_shopIntroEdit[p], BOTC_ShopIntroText(p), PlayerGroupSingle(p));", body)


class ShopIntroValidationTests(unittest.TestCase):
    """20 字上限、字符白名单、禁用词、防冒名。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load()

    def test_length_limit_counts_visible_units_only(self) -> None:
        body = function_body(self.text, "BOTC_ShopIntroCheck")
        self.assertIn("BOTC_TextUnitEnd(v, i, n)", body)
        self.assertIn("cnt = cnt + 1;", body)
        self.assertIn("cnt > 20", body)
        # 颜色标签在计数前先被 BOTC_ChatNoColor 去掉，所以不计入 20 字。
        self.assertIn("v = BOTC_ChatNoColor(s);", body)

    def test_return_codes_documented(self) -> None:
        body = function_body(self.text, "BOTC_ShopIntroCheck")
        for code in ("return 1;", "return 2;", "return 3;", "return 4;"):
            self.assertIn(code, body)

    def test_allowed_punctuation_whitelist(self) -> None:
        raw = function_body_raw(self.text, "BOTC_ShopIntroCharOk")
        for ch in ALLOWED_PUNCT:
            self.assertIn(f'ch == "{ch}"', raw, f"白名单缺少允许的标点 {ch}")

    def test_ascii_letters_digits_and_space_allowed(self) -> None:
        raw = function_body_raw(self.text, "BOTC_ShopIntroCharOk")
        self.assertIn('if (ch == " ")', raw)
        self.assertIn("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789", raw)
        self.assertIn('StringCompare(ch, "一", true)', raw)
        self.assertIn('StringCompare(ch, "鿿", true)', raw)

    def test_forbidden_tokens_rejected(self) -> None:
        raw = function_body_raw(self.text, "BOTC_ShopIntroCheck")
        self.assertIn('StringFind(v, "【", false)', raw)
        self.assertIn('StringFind(v, "】", false)', raw)
        self.assertIn('StringFind(v, "@@", false)', raw)
        self.assertIn('StringFind(v, "说书人", false)', raw)
        self.assertIn('StringFind(v, "----", false)', raw)
        self.assertIn('"玩家" + IntToString(d)', raw)
        self.assertIn("for (d = 0; d <= 9; d += 1)", raw)

    def test_system_prefix_is_written_by_code(self) -> None:
        raw = function_body_raw(self.text, "BOTC_ShopIntroAnnounce")
        self.assertIn('BOTC_PubLinePlain("【入场】" + s);', raw)
        # 不走 BOTC_SysNormalize / BOTC_PubAnnounce，避免前缀被改写成分类标签。
        self.assertNotIn("BOTC_SysNormalize", raw)
        self.assertNotIn("BOTC_PubAnnounce", raw)
        self.assertNotIn("进入了小镇", raw)
        self.assertNotIn("玩家寄语", raw)

    def test_render_revalidates_and_strips_color(self) -> None:
        body = function_body(self.text, "BOTC_ShopIntroBody")
        raw = function_body_raw(self.text, "BOTC_ShopIntroBody")
        self.assertIn("if (!BOTC_ShopHasColor(p))", body)
        self.assertIn("s = BOTC_ChatNoColor(s);", body)
        self.assertIn("if (BOTC_ShopIntroCheck(p, s) != 0)", body)
        self.assertIn('return "";', raw)
        announce = function_body(self.text, "BOTC_ShopIntroAnnounce")
        self.assertIn("BOTC_ShopIntroBody(p, s)", announce)


class ShopIntroColorGateTests(unittest.TestCase):
    """颜色是 AND 门：必须同时拥有【彩色名称】。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load()

    def test_color_tags_require_color_name_purchase(self) -> None:
        body = function_body(self.text, "BOTC_ShopIntroCheck")
        self.assertIn("canColor = BOTC_ShopHasColor(p);", body)
        self.assertIn("if (!canColor)", body)
        self.assertIn("s = BOTC_ChatNoColor(s);", body)
        # 【自动补齐 </c>】（2026-12-22）：校验改用补齐函数，只写开标签不再算格式错误。
        self.assertIn("if (canColor && StringLength(BOTC_ShopIntroColorClosed(s)) <= 0)", body)

    def test_save_strips_color_when_not_purchased(self) -> None:
        body = function_body(self.text, "BOTC_ShopIntroSave")
        self.assertIn("if (!BOTC_ShopHasColor(p))", body)
        self.assertIn("s = BOTC_ChatNoColor(s);", body)

    def test_status_reports_purchase_and_preview(self) -> None:
        raw = function_body_raw(self.text, "BOTC_ShopIntroStatus")
        self.assertIn("尚未购买", raw)
        self.assertIn("当前文本为空（进图不播报）", raw)
        self.assertIn('return "预览：【入场】" + s;', raw)


class ShopIntroQueueTests(unittest.TestCase):
    """进图队列：过滤、时机、丢弃与不重播。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load()

    def test_queue_filters_valid_players_only(self) -> None:
        body = function_body(self.text, "BOTC_ShopIntroQueueBuild")
        self.assertIn("for (p = 1; p <= 13; p += 1)", body)
        self.assertIn("if (PlayerType(p) != 1)", body)
        self.assertIn("if (PlayerStatus(p) == 2)", body)
        self.assertIn("if (g_banKicked[p])", body)
        self.assertIn("if (!BOTC_ShopHasIntro(p))", body)
        self.assertIn("if (StringLength(BOTC_ShopIntroText(p)) <= 0)", body)
        self.assertIn("g_shopIntroQ[g_shopIntroQN] = p;", body)

    def test_queue_includes_teller(self) -> None:
        body = function_body(self.text, "BOTC_ShopIntroQueueBuild")
        self.assertNotIn("g_teller", body, "说书人同样可以购买并播报，队列不能排除说书人")

    def test_blacklist_kick_marks_seat(self) -> None:
        body = function_body(self.text, "BOTC_BanCheck")
        self.assertIn("g_banKicked[p] = true;", body)
        init = function_body(self.text, "BOTC_Init")
        self.assertIn("g_banKicked[p] = false;", init)

    def test_queue_built_after_ban_check(self) -> None:
        init = function_body(self.text, "BOTC_Init")
        ban = init.index("BOTC_BanCheck();")
        build = init.index("BOTC_ShopIntroQueueBuild();")
        self.assertGreater(build, ban, "入场播报必须排在黑名单踢人之后")
        board = init.index("BOTC_BoardOpen();")
        self.assertGreater(ban, board, "场次播报在 BOTC_BoardOpen 内，必须先于入场播报")

    def test_queue_played_once_per_map(self) -> None:
        build = function_body(self.text, "BOTC_ShopIntroQueueBuild")
        self.assertIn("if (g_shopIntroQueued)", build)
        self.assertIn("g_shopIntroQueued = true;", build)
        # 整个脚本只有 BOTC_Init 一个调用点；第二局 BOTC_BoardOpen 不会重排。
        self.assertEqual(self.text.count("BOTC_ShopIntroQueueBuild();"), 1)
        self.assertNotIn("BOTC_ShopIntroQueueBuild();", function_body(self.text, "BOTC_BoardOpen"))

    def test_tick_plays_one_per_half_second(self) -> None:
        tick = function_body(self.text, "BOTC_Tick_Func")
        self.assertIn("BOTC_ShopIntroTick();", tick)
        player = function_body(self.text, "BOTC_ShopIntroTick")
        self.assertIn("p = g_shopIntroQ[g_shopIntroQI];", player)
        self.assertIn("g_shopIntroQI = g_shopIntroQI + 1;", player)
        self.assertIn("BOTC_ShopIntroAnnounce(p);", player)

    def test_queue_dropped_when_logs_cleared_or_board_closed(self) -> None:
        clear = function_body(self.text, "BOTC_ClearAllLogs")
        self.assertIn("BOTC_ShopIntroQueueDrop();", clear)
        tick = function_body(self.text, "BOTC_ShopIntroTick")
        self.assertIn("if (!g_boardOpen)", tick)
        self.assertIn("BOTC_ShopIntroQueueDrop();", tick)

    def test_queue_skips_left_player_at_play_time(self) -> None:
        tick = function_body(self.text, "BOTC_ShopIntroTick")
        self.assertIn("PlayerStatus(p) == 2", tick)


class ShopIntroPanelTests(unittest.TestCase):
    """积分商店面板：商品行、输入框、保存 / 预览 / 清空，只有本人能改。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load()

    def test_panel_builds_all_controls(self) -> None:
        body = function_body(self.text, "BOTC_BuildShop")
        for control in (
            "g_shopIntroBuy[p] = BOTC_NewButton(",
            "g_shopIntroEdit[p] = BOTC_NewEdit(",
            "g_shopIntroSave[p] = BOTC_NewButton(",
            "g_shopIntroPreview[p] = BOTC_NewButton(",
            "g_shopIntroClear[p] = BOTC_NewButton(",
            "g_shopIntroLbl[p] = BOTC_NewLabel(",
        ):
            self.assertIn(control, body)
        raw = function_body_raw(self.text, "BOTC_BuildShop")
        for label in ("购买（5000 积分）", '"保存"', '"预览"', '"清空"', "【入场播报】5000 积分"):
            self.assertIn(label, raw)

    def test_render_shows_purchase_state(self) -> None:
        body = function_body(self.text, "BOTC_ShopRender")
        raw = function_body_raw(self.text, "BOTC_ShopRender")
        self.assertIn("if (BOTC_ShopHasIntro(p))", body)
        self.assertIn("g_statSnapPt[p] < 5000", body)
        self.assertIn('btn = "积分不足（需 5000）";', raw)
        self.assertIn("g_shopIntroLbl[p], StringToText(BOTC_ShopIntroStatus(p))", body)

    def test_shop_is_private_to_owner(self) -> None:
        for name in ("BOTC_ShopOpen", "BOTC_ShopIntroClear", "BOTC_ShopIntroPreview"):
            raw = function_body_raw(self.text, name)
            self.assertIn("PlayerGroupSingle(p)", raw, f"{name}() 必须只对本人生效")
            self.assertNotIn("PlayerGroupAll()", raw, f"{name}() 不能整场广播面板操作")
        save = function_body(self.text, "BOTC_ShopIntroSave")
        self.assertIn("libNtve_gf_DialogItemEditValue(g_shopIntroEdit[p], p)", save)

    def test_entry_hidden_during_naming_phase(self) -> None:
        intro = function_body(self.text, "BOTC_IntroBegin")
        self.assertIn("DialogSetVisible(g_jrBtnDlg[p], PlayerGroupAll(), false);", intro)
        hide = function_body(self.text, "BOTC_HideAllUI")
        self.assertIn("DialogSetVisible(g_shopDlg[p], PlayerGroupAll(), false);", hide)
        self.assertIn("g_shopOn[p] = 0;", hide)

    def test_warning_dedupe_flag_reset(self) -> None:
        init = function_body(self.text, "BOTC_Init")
        self.assertIn("g_shopPtWarnedI[p] = false;", init)
        close = function_body(self.text, "BOTC_ShopClose")
        self.assertIn("g_shopPtWarnedI[p] = false;", close)
        reset = function_body(self.text, "BOTC_ResetGameVars")
        self.assertIn("g_shopPtWarnedI[i] = false;", reset)


class ShopIntroGlobalsTests(unittest.TestCase):
    """全局声明与队列状态初始化。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load()

    def test_declares_queue_state(self) -> None:
        lines = {line.strip() for line in self.text.splitlines()}
        for decl in (
            "int[14]     g_shopIntroQ;       // 待播报的物理座位",
            "int         g_shopIntroQN;      // 队列长度",
            "int         g_shopIntroQI;      // 下一条下标",
            "bool        g_shopIntroQueued;  // 本图是否已经排过队列（只排一次）",
            "bool[14]    g_banKicked;      // 本图被黑名单踢出的物理座位（进图播报跳过；BOTC_BanCheck 置位）",
        ):
            self.assertIn(decl, lines)

    def test_declares_panel_controls(self) -> None:
        lines = {line.strip() for line in self.text.splitlines()}
        for decl in (
            "int[14]     g_shopIntroBuy;     // 【入场播报】商品购买按钮（已购买后置灰显示）",
            "int[14]     g_shopIntroEdit;    // 【入场播报】文本输入框",
            "int[14]     g_shopIntroSave;    // 【入场播报】保存按钮",
            "int[14]     g_shopIntroPreview; // 【入场播报】预览按钮",
            "int[14]     g_shopIntroClear;   // 【入场播报】清空按钮（停播，不退款）",
            "int[14]     g_shopIntroLbl;     // 【入场播报】状态 / 预览文本",
            "bool[14]    g_shopPtWarnedI;    // 「积分不足 5000，无法购买【入场播报】。」已播报过一次",
        ):
            self.assertIn(decl, lines)

    def test_queue_resets_before_build(self) -> None:
        body = function_body(self.text, "BOTC_ShopIntroQueueBuild")
        first_reset = body.index("g_shopIntroQN = 0;")
        guard = body.index("if (g_shopIntroQueued)")
        self.assertLess(first_reset, guard)


class ShopIntroColorCloseTests(unittest.TestCase):
    """只写开标签时自动补齐 `</c>`：直接执行 BOTC_ShopIntroColorClosed() 的真实函数体。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load()
        cls.body = executable_body(cls.text, "BOTC_ShopIntroColorClosed")

    def close(self, text: str) -> str:
        funcs = {
            "StringLength": lambda s: len(s),
            "StringSub": lambda s, start, end: s[start - 1 : end],
            "BOTC_IsHexChar": lambda ch: ch != "" and ch in HEX_CHARS,
        }
        result = run_function_body(self.body, {"s": as_byte_view(text)}, funcs)
        return from_byte_view(result)

    def test_single_unclosed_tag_is_closed(self) -> None:
        self.assertEqual(
            self.close('<c val="ffffff">大家好'),
            '<c val="ffffff">大家好</c>',
        )

    def test_unclosed_tag_in_the_middle_closes_at_end(self) -> None:
        self.assertEqual(
            self.close('前<c val="ff0000">中后'),
            '前<c val="ff0000">中后</c>',
        )

    def test_multiple_unclosed_tags_pair_as_stack(self) -> None:
        # 按开标签出现顺序栈式配对：后开的先补，两个 `</c>` 都落在正文末尾。
        self.assertEqual(
            self.close('<c val="ff0000">红<c val="00ff00">绿'),
            '<c val="ff0000">红<c val="00ff00">绿</c></c>',
        )
        self.assertEqual(
            self.close('<c val="111111">A<c val="222222">B<c val="333333">C'),
            '<c val="111111">A<c val="222222">B<c val="333333">C</c></c></c>',
        )

    def test_already_closed_text_is_untouched(self) -> None:
        for text in (
            '<c val="ff0000">红</c>',
            '前<c val="ff0000">红</c>后<c val="00ff00">绿</c>',
            '<c val="ff0000"><c val="00ff00">嵌套</c></c>',
            "没有任何标签的纯文字",
        ):
            self.assertEqual(self.close(text), text, text)

    def test_hex_case_is_preserved(self) -> None:
        self.assertEqual(
            self.close('<c val="FFFFFF">大写'),
            '<c val="FFFFFF">大写</c>',
        )
        self.assertEqual(
            self.close('<c val="AaBbCc">混合'),
            '<c val="AaBbCc">混合</c>',
        )

    def test_tag_spelling_variants_are_still_rejected(self) -> None:
        # 标签名大小写、单引号、缺字符、多余空格都按原规则拒绝，不放宽。
        for text in (
            '<c VAL="ffffff">大写标签',
            '<C val="ffffff">大写标签',
            "<c val='ffffff'>单引号",
            '<c  val="ffffff">双空格',
            '<c val="ffffff" >多余空格',
            '<c val="fffff">五位',
            '<c val="fffffff">七位',
            '<c val="gggggg">非十六进制',
            '<c val="ff 000">含空格',
            '<c val="">空值',
            '<c val=ffffff>缺引号',
        ):
            self.assertEqual(self.close(text), "", text)

    def test_other_tags_and_at_sign_are_still_rejected(self) -> None:
        for text in (
            "<b>粗体</b>",
            '<c val="ffffff">正常<i>斜体',
            "带@符号",
            "带>尖括号",
        ):
            self.assertEqual(self.close(text), "", text)

    def test_unexpected_closing_tag_is_rejected(self) -> None:
        # 没有对应开标签的多余 `</c>` 属于顺序异常，不静默丢弃，直接判格式错误。
        for text in (
            "前</c>后",
            '<c val="ffffff">A</c></c>',
            "</c>",
        ):
            self.assertEqual(self.close(text), "", text)

    def test_empty_input_returns_empty(self) -> None:
        self.assertEqual(self.close(""), "")

    def test_long_input_is_kept_whole(self) -> None:
        text = '<c val="abcdef">' + "字" * 20 + '<c val="123456">' + "词" * 20
        result = self.close(text)
        self.assertEqual(result, text + "</c></c>")
        self.assertEqual(len(from_byte_view(as_byte_view(result))), len(text) + 8)

    def test_save_then_edit_roundtrip_is_stable(self) -> None:
        # 保存写入的是补齐后的正文；再次打开编辑框读回、再存一次不得重复补或改写。
        for text in (
            '<c val="ffffff">大家好',
            '<c val="ff0000">红<c val="00ff00">绿',
            '<c val="ff0000">红</c>蓝',
            "纯文字",
        ):
            saved = self.close(text)
            self.assertEqual(self.close(saved), saved, text)
            # 在已保存正文后面继续输入，仍然只补最后缺的那一个闭合标签。
            edited = saved + '<c val="0000ff">追加'
            self.assertEqual(self.close(edited), edited + "</c>", text)

    def test_visible_text_is_unaffected(self) -> None:
        # 补齐只影响渲染闭合，不改变去掉标签后的可见文字。
        body = function_body(self.text, "BOTC_ShopIntroCheck")
        self.assertIn("v = BOTC_ChatNoColor(s);", body)


class ShopIntroColorCloseWiringTests(unittest.TestCase):
    """保存 / 预览 / 播报三条路径都在入库或显示前补齐，提示文案不改。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load()

    def test_save_preview_body_all_close_tags(self) -> None:
        for name in ("BOTC_ShopIntroSave", "BOTC_ShopIntroPreview", "BOTC_ShopIntroBody"):
            body = function_body(self.text, name)
            self.assertIn("s = BOTC_ShopIntroColorClosed(s);", body, name)

    def test_save_writes_closed_text_in_the_same_order(self) -> None:
        raw = function_body_raw(self.text, "BOTC_ShopIntroSave")
        close = raw.index("s = BOTC_ShopIntroColorClosed(s);")
        write = raw.index('BankValueSetFromString(bk, "shop", "introTxt", s);')
        self.assertLess(close, write, "必须先补齐再写 bank")

    def test_format_error_prompt_unchanged(self) -> None:
        raw = function_body_raw(self.text, "BOTC_ShopIntroSave")
        self.assertIn('颜色代码格式不正确：只允许 <c val=\\"RRGGBB\\">文字</c>。', raw)
        preview = function_body_raw(self.text, "BOTC_ShopIntroPreview")
        self.assertIn('预览不可用：颜色代码只允许 <c val=\\"RRGGBB\\">文字</c>。', preview)

    def test_color_function_declared_and_hex_still_checked(self) -> None:
        lines = {line.strip() for line in self.text.splitlines()}
        self.assertIn(
            "string BOTC_ShopIntroColorClosed (string s);  // 入场播报：补齐漏写的 </c>（非法返回空串）",
            lines,
        )
        body = function_body(self.text, "BOTC_ShopIntroColorClosed")
        self.assertIn("BOTC_IsHexChar(StringSub(code, j, j))", body)
        self.assertIn("for (j = 1; j <= 6; j += 1)", body)


if __name__ == "__main__":
    unittest.main()
