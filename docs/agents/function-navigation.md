# 函数导航

返回 [AGENTS.md](../../AGENTS.md)。这里只列入口；修改前必须读取函数体、调用点和相关全局变量。符号可能随重构变化，若发现失效名称，先用精确功能字符串搜索实际函数，再修正本页。

- 初始化：`BOTC_Init()`。
- 周期逻辑：`BOTC_Tick_Func()`。
- 点击分发：`BOTC_Click_Func()` / `BOTC_ClickDo()` / `BOTC_ClickPanelShared()`（阶段无关的面板与说书人工具，在分段之前统一调用一次）。
- 聊天分发：`BOTC_Chat_Func()` / `BOTC_ChatDo()`。
- 系统信息格式：`BOTC_SysNormalize()` / `BOTC_SysNormalizeCat()` / `BOTC_SysSubText()` / `BOTC_SysPunct()` / `BOTC_SysUnitFix()` / `BOTC_SysTagCanon()` / `BOTC_SysTagColor()` / `BOTC_SysCatColor()` / `BOTC_PubAnnounce()` / `BOTC_PmStore()` / `BOTC_Notice()`。
- 玩家情报：`BOTC_InfoSend()`（统一发送 + 可选说书人回执）、`BOTC_InfoRoleLine()`、`BOTC_InfoSeatLine()`、`BOTC_InfoSeatRoleLine()`、`BOTC_InfoNumLine()`、`BOTC_TellAlignChange()`、`BOTC_ChangeRoleMsg()`。
- UI 创建：各界面的 Build 前缀函数，例如 `BOTC_BuildSeatList()`。
- 座位：`BOTC_PosOf()`、`BOTC_BuildSeatList()`、`BOTC_AfterSeatChange()`。
- 中途退出 / 说书人退出：`BOTC_LeftCheck()`、`BOTC_TellerLeftHandover()`、`BOTC_ClearLeftSeats()`。
- 身份能力：`BOTC_SeatTrueRole()`、`BOTC_SetSeatRole()`、`BOTC_HasAbility()`、`BOTC_AbilityWorks()`、`BOTC_AbilitySeat()`、`BOTC_AbilityInPlay()`、`BOTC_SeatImpaired()`、`BOTC_SourceGoneCleanup()`。
- 角色数据：`BOTC_GrimInitData()`、`BOTC_InitRoleTexts()`、`BOTC_BoardHasRole()`、`BOTC_RoleOnBoard()`。
- 剧本角色表：`BOTC_PanelToggle()`、`BOTC_AbilityOpen()`、`BOTC_AbNewRender()`、`BOTC_AbClose()`、`BOTC_BuildAbNew()`（旧贴图面板与自绘面板已删除，不要再补 `BuildAbility` / `BuildRoleList` 一类入口）。
- 板子：`BOTC_BoardOpen()`、`BOTC_BoardRender()`、`BOTC_BoardPick()`、`BOTC_BoardFinish()`、`BOTC_BoardSwitch()`、`BOTC_BoardManualWakeOnly()`、`BOTC_BoardManualOnly()`、`BOTC_BoardManualNotice()`。
- 自定义板：`BOTC_CustomOpenSlot()`、`BOTC_CustomSection()`、`BOTC_CustomSaveBank()`、`BOTC_CustomLoadBank()`、`BOTC_CustomBankApply()`。
- 自定义剧本分享码：`BOTC_BuildShare()`、`BOTC_ShareOpen()`、`BOTC_ShareClose()`、`BOTC_ShareExport()`、`BOTC_ShareImport()`、`BOTC_ShareDecode()`、`BOTC_ShareCheck()`、`BOTC_ShareBuild()`、`BOTC_ShareApply()`。
- 私货商人：`BOTC_BootleggerCapture()`、`BOTC_BootleggerEditRefresh()`、`BOTC_BootleggerEffectiveText()`、`BOTC_BootleggerSyncText()`、`BOTC_BootleggerAnnounce()`。
- 积分商店：`BOTC_BuildShop()`、`BOTC_ShopRender()`、`BOTC_ShopBuyColor()`、`BOTC_ShopHasColor()`、`BOTC_ShopBuyIntro()`、`BOTC_ShopHasIntro()`、`BOTC_ShopIntroText()`、`BOTC_ShopIntroCharOk()`、`BOTC_ShopIntroColorClosed()`、`BOTC_ShopIntroCheck()`、`BOTC_ShopIntroBody()`、`BOTC_ShopIntroAnnounce()`、`BOTC_ShopIntroSave()`、`BOTC_ShopIntroPreview()`、`BOTC_ShopIntroClear()`、`BOTC_ShopIntroTick()`。
- 发牌：`BOTC_Deal()`、`BOTC_ConfirmDeal()`、`BOTC_RsOpen()`、`BOTC_RsRender()`、`BOTC_RsToggle()`、`BOTC_RsRandom()`、`BOTC_RsApply()`、`BOTC_StartCompCheck()`、`BOTC_GameStart()`、`BOTC_ResetGameVars()`。
- 认知偏差自动发放：`BOTC_HermitCogSync()`（隐士 174，剧本含酒鬼 / 疯子时打 179）、`BOTC_WudaoCogHermitOk()`（悟道者 118 的认知候选是否允许隐士）、`BOTC_PutCogCover()`、`BOTC_CogTokOf()`。
- 魔典和技能：`BOTC_GrimRender()`、`BOTC_GrimRelayout()`、`BOTC_PickOpen()`、`BOTC_PickChoose()`、`BOTC_PickFilter()`、`BOTC_SkillOpen()`、`BOTC_SkillRender()`、`BOTC_SkillConfirm()`、`BOTC_SkillBtnRender()`。
- 局内测试模式（按人数自动常驻）：`BOTC_TestSoloOn()`、`BOTC_TestModeSync()`、`BOTC_TestProxyArm()`、`BOTC_TestSeatSink()`、`BOTC_InfoSeat()`、`BOTC_SeatGroup()`、`BOTC_SeatPid()`。
- 声称和 token：`BOTC_DeclareOpen()`、`BOTC_DeclareRender()`、`BOTC_DeclareClick()`、`BOTC_TokOpen()`、`BOTC_TokRender()`、`BOTC_TokHidden()`、`BOTC_TokToggleAt()`。
- 私聊：`BOTC_RequestChat()`、`BOTC_RequestJoinSess()`、`BOTC_RequestJoin()`、`BOTC_CreateSess()`、`BOTC_JoinSess()`、`BOTC_Leave()`、`BOTC_SessRepair()`。
- 私聊加入两阶段：`BOTC_RequestJoinSessTo()`、`BOTC_JoinAskClearPlayer()`、`BOTC_JoinMemberYes()`、`BOTC_JoinMemberNo()`、`BOTC_JoinAskOwner()`、`BOTC_JoinVoid()`。
- 昼夜死亡：`BOTC_NightGo()`、`BOTC_DawnResolve()`、`BOTC_DawnReveal()`、`BOTC_DeathToggle()`、`BOTC_MarkDeath()`、`BOTC_MarkDeadPlain()`、`BOTC_DeathBlocker()`、`BOTC_CheckWin()`，以及其他 `MarkDeath` / `MarkDead` 系列函数。
- 夜间行动：`BOTC_WakeApply()`、`BOTC_WakeToggle()`、`BOTC_AutoWakeNext()`、`BOTC_WakeManualAt()`、`BOTC_WakeManualApply()`、`BOTC_NightOrder()`、`BOTC_TellerPmTo()`。
- 首夜互认：`BOTC_AutoWakeEvilStep()`、`BOTC_EvilMinionInfoSend()`、`BOTC_EvilDemonInfoSend()`、`BOTC_EvilInfoManualTopUp()`、`BOTC_SendFirstNightMinionInfo()`、`BOTC_SendFirstNightDemonInfo()`。
- 酿酒师预写信息：`BOTC_BrewerSubmit()`、`BOTC_BrewerOffer()`、`BOTC_BrewerRecApply()`、`BOTC_BrewerAskClick()`、`BOTC_BrewerWakeClose()`、`BOTC_BrewerRecClear()`、`BOTC_BrewerRecResetAll()`。
- 书生：`BOTC_PedantWakeSeat()`、`BOTC_PedantOpen()`、`BOTC_PedantResolve()`、`BOTC_PedantDawnClear()`。
- 狐媚娘：`BOTC_VixenChoose()`、`BOTC_VixenSync()`、`BOTC_VixenExecPending()`、`BOTC_VixenNightStep()`、`BOTC_VixenClear()`。
- 饕餮：`BOTC_BuildTaotie()`、`BOTC_TaotieOpen()`、`BOTC_TaotieToggle()`、`BOTC_TaotieSubmit()`、`BOTC_TaotieNone()`、`BOTC_TaotieClear()`；三键与麻脸巫婆【全部阻止】由 `BOTC_ClickPanelShared()` 分发，后者动作为 `BOTC_HagAllClick()`。
- 提名：`BOTC_NomOpen()`、`BOTC_NomClose()`、`BOTC_NomPick()`、`BOTC_NomTally()`、`BOTC_NomFreeFunc()`、`BOTC_NomSelfFunc()`、`BOTC_NomFullNotice()`、`BOTC_PhaseSet()`。
- 小提琴手（183）中途加入与比赛：`BOTC_FiddlerStart()`、`BOTC_FiddlerCancel()`、`BOTC_FiddlerDemonPick()`、`BOTC_FiddlerFoePick()`、`BOTC_FiddlerVoteStart()`、`BOTC_FiddlerPick()`、`BOTC_FiddlerVoteEnd()`、`BOTC_FiddlerReset()`、`BOTC_FiddlerTimer_Func()`、`BOTC_LegMidRole()`。
- 存档：`BOTC_BankInit()`、`BOTC_MyBank()`、`BOTC_BankEnsure()`、`BOTC_StatsSnapTake()`、`BOTC_StatsRecord()`、`BOTC_StatsRender()`、`BOTC_StatsSaveTick()`、`BOTC_StatsSaveFlush()`。
- 存档完整性（P0 `acct` 段）：`BOTC_AcctSeal()`、`BOTC_AcctCheck()`、`BOTC_AcctHash()`、`BOTC_AcctDigest()`、`BOTC_AcctKeyInt()`、`BOTC_AcctAuditPush()`、`BOTC_AcctNoteFlush()`；离线审计用 `python tools/bank_audit.py <存档>`。
- 场次幂等与可信门控（P2 本地部分）：`BOTC_MatchNewId()`、`BOTC_MatchSeen()`、`BOTC_MatchAppend()`、`BOTC_AcctTrusted()`、`BOTC_TrustStat()`、`BOTC_TrustStatOf()`；判定读点必须走后三个 helper。
