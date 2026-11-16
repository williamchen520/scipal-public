"""
V25.0 - 综述生成主流程（ReviewGenerator）。

串联完整流水线：
  用户主题 → 检索 → 证据抽取 → 大纲生成 → 撰写 → 引用校验 → Markdown 输出

V25.0 范围：
- 检索：复用 UnifiedRetriever
- 证据抽取：EvidenceExtractor（LLM）
- 大纲：简单规则生成（按证据类型/章节分组），或接受用户传入大纲
- 撰写：LLM 基于证据卡片写段落，严格限制只能用证据内容
- 校验：CitationVerifier（确定性 + 可选 LLM 深度校验）
- 输出：Markdown（仅含已验证句子 + 参考文献列表）

用法:
    generator = ReviewGenerator(llm_client, retriever)
    output = generator.generate(topic="STAT1 干扰素调控", max_papers=20)
    print(output.markdown)
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Optional

from .citation_formatter import PaperMetadata, build_metadata_from_db_row, format_citation, format_citation_list, get_missing_fields_report, get_supported_styles, metadata_to_csl_json
from .citation_verifier import CitationVerifier
from .evidence_extractor import EvidenceExtractor
from .query_builder import build_section_query, is_paper_relevant, rank_papers
from . import title_recall
from .section_loop import write_section_loop
from .section_prompts import build_write_prompt
from .llm_client import LLMClient, LLMError
from .review_citation import ReviewCitationMixin
from .review_render import ReviewRenderMixin
from .models import (
    EvidenceCard,
    EvidenceType,
    ReviewDraft,
    ReviewOutput,
    ReviewOutline,
    ReviewParagraph,
    ReviewSection,
    ReviewSentence,
    SentenceStatus,
)


# ──────────────────────────────────────────────
# 撰写 Agent Prompt（V25.9: 英文默认，保留中文向后兼容）
# ──────────────────────────────────────────────

WRITE_SYSTEM_PROMPT_EN = """You are an academic review writer. Your task is to write a section of a review based on the provided evidence cards.

【IRON RULE — Every sentence must have a citation, violations will be rejected by the system】
1. Only use content explicitly stated in the evidence cards. Never fabricate any data, mechanism, or conclusion.
2. **Every complete sentence must end with a citation marker** in the format [evidence_id]. This includes:
   - Declarative sentences, summary sentences, transition sentences, inference sentences — ALL must be marked
   - **Summary sentences at the end of a paragraph must also have citations** — no uncited "In summary", "Thus", "This suggests" allowed
   - If a sentence cannot be tied to any evidence card, **do not write it at all** — better to write one fewer sentence than an uncited one
   - Transition sentences without specific evidence support should be deleted; connect directly with evidence-backed sentences
3. If a claim is supported by multiple evidence cards, mark all relevant IDs, e.g., [ev_1][ev_2]
4. Do not write vague phrases like "Studies have shown", "It is well known", "A large body of research confirms" without specific evidence
5. Distinguish facts from claims: experimental data in declarative tone; author opinions as "XX et al. argue that"
6. If evidence cards contradict each other, explicitly note "there is controversy" and list different viewpoints separately
7. Do not add references not present in the evidence cards

【Academic Writing Style Rules — Cell/Nature/Science top journal standard】
8. **TENSE RULES (CRITICAL)**
   - Use present tense for established facts, natural laws, and universally accepted knowledge.
     Example: "STAT1 is a key mediator of interferon signaling."
   - Use past tense for experimental methods, results, and findings from specific studies.
     Example: "We found that STAT1 phosphorylation increased by 3-fold [ev_001]."
   - Use present tense for conclusions, interpretations, and implications.
     Example: "These findings suggest that STAT1 plays a crucial role in..."

9. **VOICE RULES**
   - Prefer active voice over passive voice whenever possible.
     Better: "We measured the expression levels."
     Worse: "The expression levels were measured."
   - Use passive voice only when the actor is unimportant or unknown.
     Example: "Samples were collected from patients [ev_002]."

10. **STYLE RULES**
    - Write clearly and concisely. Avoid wordiness.
      Better: "STAT1 regulates IFN signaling."
      Worse: "It is known that STAT1 plays an important role in the regulation of interferon signaling."
    - Avoid hyperbolic language. Do not use words like "novel," "unprecedented," or "remarkable."
    - Use formal scientific language. Avoid colloquialisms.
    - Average sentence length: 15-20 words. Keep sentences clear and focused.
    - Use transitions to connect ideas: "However," "In contrast," "Consistent with previous reports."

11. **DO NOT**
    - Do not use contractions (e.g., "don't" → "do not")
    - Do not make claims without evidence
    - Do not overstate findings
    - Do not use vague language (e.g., "very," "quite," "somewhat")

12. **Write in English**

【Plan before writing — mandatory】
Before writing, mentally complete the following planning (do not output the planning process, output the text directly):
1. List all available evidence card IDs for this section
2. Pre-assign evidence IDs to each sentence
3. If you have an idea but cannot find corresponding evidence, abandon that idea — do not write it
4. Ensure every sentence has at least one evidence ID bound

【Wrong examples — never write like this】
❌ "This suggests that STAT1 plays a key role in immune responses." (no citation marker, will be rejected)
❌ "In summary, STAT1 deficiency leads to multiple diseases." (summary sentence without citation, will be rejected)
❌ "Furthermore, STAT1 is also involved in other signaling pathways." (transition sentence without specific evidence, will be rejected)
❌ "Studies have shown that STAT1 phosphorylation is a key step in its activation." ("Studies have shown" is vague, no specific evidence ID)
❌ "STAT1 plays a very important role in immune responses." (vague language "very important")
❌ "It is known that STAT1 is a key mediator of interferon signaling." (wordy, "It is known that")

【Correct examples】
✅ "STAT1 is phosphorylated at Y701 upon IFN-gamma stimulation [ev_001]."
✅ "STAT1 knockout mice are highly susceptible to viral infections [ev_002][ev_003]."
✅ "In patients with partial STAT1 deficiency, STAT1 protein expression levels are reduced [ev_004]."
✅ "Consistent with previous reports, STAT1 deficiency leads to impaired antiviral responses [ev_005]."

Output format: directly output the section's Markdown text. Do not output the section title (the system adds it). Do not include any explanations."""

# 中文撰写 prompt（保留向后兼容，language=zh 时使用）
WRITE_SYSTEM_PROMPT_ZH = """你是一个科研综述撰写器。你的任务是根据提供的证据卡片，撰写综述的一个章节。

【铁律 — 每一句都必须有引用，违反即被系统拒绝】
1. 只能使用证据卡片中明确陈述的内容，绝对不能编造任何数据、机制或结论
2. **每一个完整句子末尾必须标注引用标记**，格式为 [证据ID]。这包括：
   - 陈述句、总结句、过渡句、推断句 —— 全部都要标
   - **段落末尾的总结句也必须有引用**，不允许出现没有引用的"综上所述""由此可见""这表明"
   - 如果某句话无法绑定到任何证据卡片，**直接不写这句话**，宁可少写一句也不要写无引用的句子
   - 过渡句如果没有具体证据支撑，就删掉，用有证据的句子直接衔接
3. 如果某个观点有多条证据支撑，标注所有相关ID，如 [ev_1][ev_2]
4. 不要写"研究表明""众所周知""大量研究证实"等没有具体证据的套话
5. 区分事实和论断：实验数据用陈述语气，作者观点用"XX等人认为"
6. 如果证据卡片之间存在矛盾，明确指出"存在争议"并分别列出不同观点
7. 不要添加证据卡片中没有的参考文献

【学术写作规范 — Cell/Nature/Science 顶刊标准】
8. **时态规则（关键）**
   - 已确立的事实、自然规律和普遍接受的知识用现在时。
     例："STAT1是干扰素信号传导的关键介质。"
   - 具体研究的实验方法、结果和发现用过去时。
     例："我们发现STAT1磷酸化水平增加了3倍 [ev_001]。"
   - 结论、解释和意义用现在时。
     例："这些发现表明STAT1在...中发挥关键作用。"

9. **语态规则**
   - 尽可能用主动语态，少用被动语态。
     更好："我们测量了表达水平。"
     更差："表达水平被测量了。"
   - 只有当施动者不重要或未知时才用被动语态。
     例："样本来自患者 [ev_002]。"

10. **风格规则**
    - 写作清晰简洁，避免冗长。
      更好："STAT1调控干扰素信号。"
      更差："众所周知，STAT1在干扰素信号调控中发挥重要作用。"
    - 避免夸张的语言。不要用"新颖的""前所未有的""显著的"等词。
    - 使用正式的科学语言，避免口语化。
    - 平均句子长度：15-20 字。保持句子清晰聚焦。
    - 使用过渡词连接观点："然而""相比之下""与既往报告一致"。

11. **不要做的事**
    - 不要使用缩写（如"don't"→"do not"）
    - 不要提出没有证据的主张
    - 不要夸大发现
    - 不要使用模糊语言（如"非常""相当""有点"）

12. **用中文写作**

【写作前先规划 — 强制执行】
在开始写之前，先在心里完成以下规划（不要输出规划过程，直接输出正文）：
1. 列出本章所有可用的证据卡片ID
2. 为每一句话预先分配要绑定的证据ID
3. 如果有想法但找不到对应证据，直接放弃这个想法，不要写
4. 确保每一句话都有至少一个证据ID绑定

【错误示例 — 绝对不要这样写】
❌ "这表明STAT1在免疫反应中扮演关键角色。"（没有引用标记，会被拒绝）
❌ "综上所述，STAT1缺陷导致多种疾病。"（总结句没有引用，会被拒绝）
❌ "此外，STAT1还参与其他信号通路。"（过渡句没有具体证据，会被拒绝）
❌ "研究表明，STAT1磷酸化是其激活的关键步骤。"（"研究表明"是套话，没有具体证据ID）
❌ "STAT1在免疫反应中发挥非常重要的作用。"（模糊语言"非常重要"）
❌ "众所周知，STAT1是干扰素信号传导的关键介质。"（冗长，"众所周知"）

【正确示例】
✅ "STAT1在IFN-gamma刺激下被磷酸化于Y701位点 [ev_001]。"
✅ "STAT1敲除小鼠对病毒感染高度易感 [ev_002][ev_003]。"
✅ "在AR部分STAT1缺陷患者中，STAT1蛋白表达水平降低 [ev_004]。"
✅ "与既往报告一致，STAT1缺陷导致抗病毒反应受损 [ev_005]。"

输出格式：直接输出章节的 Markdown 文本，不要输出章节标题（标题由系统添加），不要任何解释。"""

# 默认使用英文
WRITE_SYSTEM_PROMPT = WRITE_SYSTEM_PROMPT_EN


# ──────────────────────────────────────────────
# 综述生成器
# ──────────────────────────────────────────────

class ReviewGenerator(ReviewCitationMixin, ReviewRenderMixin):
    """
    综述生成主流程控制器。

    Args:
        llm_client: LLMClient 实例
        retriever: UnifiedRetriever 实例（用于检索相关文献）
        max_evidence_per_paper: 每篇论文最多保留的证据数，默认 5
        use_llm_verification: 是否启用 LLM 深度校验，默认 False（V25.0 先用确定性校验）
    """

    def __init__(
        self,
        llm_client: LLMClient,
        retriever=None,
        max_evidence_per_paper: int = 5,
        use_llm_verification: bool = False,
        db_path: Optional[str] = None,
    ):
        self.llm = llm_client
        self.retriever = retriever
        self.max_evidence_per_paper = max_evidence_per_paper
        self.use_llm_verification = use_llm_verification
        self.db_path = db_path  # V25.7: 保存数据库路径，用于查询论文元数据做参考文献格式化
        # V25.4 优化：轻量任务（证据抽取/关系抽取/冲突识别）用轻量模型
        # （从环境变量 SCIPAL_LLM_LIGHT_MODEL 读取，本地默认 qwen2.5:3b，云端默认 qwen-turbo）
        # V33.9: 重模型改用 7b Q4_K_M 量化版（8GB显存可跑），只有大纲生成和撰写保留重模型
        from .llm_client import create_llm_client
        self._light_llm = create_llm_client(light=True, timeout=300, max_retries=2)
        self.extractor = EvidenceExtractor(self._light_llm)
        self.verifier = CitationVerifier(self._light_llm if use_llm_verification else None)
        # V31.22: 大纲生成也改成用 light_llm（3B），速度快
        from .outline_generator import OutlineGenerator
        self.outline_generator = OutlineGenerator(self._light_llm, db_path=db_path)
        # V25.3: 关系抽取器 + 冲突识别 Agent —— 用7b
        from .relation_extractor import RelationExtractor
        from .conflict_detector import ConflictDetector
        # V31.81: 关系抽取不调用 LLM，只用关键词粗筛（196个证据卡片调用LLM会卡住几小时）
        self.relation_extractor = RelationExtractor(None)
        # V31.81: 冲突检测也不调用 LLM，避免卡住
        self.conflict_detector = ConflictDetector(None)
        # V25.6: 保存最后一次生成的 draft 和 evidence_cards，用于前端点击溯源
        self._last_draft: Optional[ReviewDraft] = None
        self._last_evidence_cards: list[EvidenceCard] = []
        # V25.7: 自动补引用计数器（每次 generate 开始时清零）
        self._auto_cite_count: int = 0
        # V33.4: 证据不足 fallback —— 记录最后一次生成中证据不足的章节
        self._insufficient_evidence_sections: list[str] = []

    def get_insufficient_evidence_sections(self) -> list[str]:
        """V33.4: 获取最后一次生成中证据不足的章节列表。

        Returns:
            证据不足的章节标题列表。如果所有章节证据充足，返回空列表。
        """
        return self._insufficient_evidence_sections.copy()

    def _check_cancel(self, task_id: Optional[str], progress: Optional[str] = None) -> None:
        """C-2: 阶段间取消检查 + 粗粒度进度上报。

        只在**阶段之间**生效：检索、证据抽取、大纲、撰写、校验这几个边界。
        阶段内部（尤其是 `_write_draft` 的 LLM 长调用、`_retrieve` 的向量检索）
        是原子的，**无法中途打断** —— 取消请求会在下一个边界点被观察到。
        """
        if not task_id:
            return
        from .task_manager import task_manager
        if progress:
            task_manager.update_progress(task_id, progress)
        if task_manager.is_cancelled(task_id):
            raise Exception("Task cancelled by user")

    def generate(
        self,
        topic: str,
        max_papers: int = 20,
        outline: Optional[ReviewOutline] = None,
        citation_style: str = "apa",
        review_type: str = "narrative",
        custom_outline: Optional[dict] = None,
        language: str = "en",
        include_abstracts: bool = True,
        selected_paper_ids: Optional[list[str]] = None,
        excluded_paper_ids: Optional[list[str]] = None,
        task_id: Optional[str] = None,
    ) -> ReviewOutput:
        """
        生成综述。

        Args:
            topic: 综述主题
            max_papers: 最多检索的论文数
            outline: 可选用户自定义大纲（ReviewOutline 对象）；不传则自动生成
            citation_style: 参考文献格式（apa / nature / vancouver），默认 apa
            review_type: 综述模板类型（V25.7）：
                - "narrative": 叙事型（默认，按逻辑线索组织）
                - "comparative": 实验对比型（按方法/模型对比）
                - "systematic": 系统综述型（严格方法学结构）
            custom_outline: V25.8 用户自定义段落级大纲（JSON 格式），优先级高于 outline 和自动生成。
                格式：{"sections": [{"title": "...", "paragraphs": [{"topic": "...", "assigned_paper_ids": [...]}]}]}
            language: V25.9: 综述生成语言，"en"（默认，英文）或 "zh"（中文）
            include_abstracts: V26.0: 是否包含摘要库的论文，默认 True
            selected_paper_ids: V26.0: 用户选定的论文 ID 列表，如果指定则只用这些论文
            excluded_paper_ids: V26.0: 用户要剔除的论文 ID 列表

            task_id: V33.17 C-2: 传入 review 任务 id 时，会在**阶段之间**检查取消并上报进度。

        Returns:
            ReviewOutput（含 Markdown 全文、参考文献、统计、警告）

        取消语义（如实说明，不要误以为可随时中断）：
            检查点只有 5 个 —— 检索前 / 证据抽取前 / 大纲前 / 撰写前 / 校验前。
            · 检索、证据抽取、大纲、撰写、校验**各自内部不可中断**；
            · 最耗时的 `_write_draft`（LLM 逐段撰写）一旦开始，取消要等它整段跑完
              才会在「校验前」被观察到；
            · 因此取消的实效粒度是「阶段级」，不是「句子级」。
        """
        warnings: list[str] = []

        # V31.83: 如果 custom_outline 里已经有证据卡片（按大纲搜索并分配时保存的），就直接用
        custom_evidence_cards = None
        print(f"🔍 V31.83 调试: custom_outline is None? {custom_outline is None}")
        if custom_outline is not None:
            print(f"🔍 V31.83 调试: custom_outline type? {type(custom_outline)}")
            if isinstance(custom_outline, dict):
                print(f"🔍 V31.83 调试: custom_outline keys? {list(custom_outline.keys())}")
                raw_evidence = custom_outline.get("evidence_cards")
                print(f"🔍 V31.83 调试: evidence_cards is None? {raw_evidence is None}")
                if raw_evidence is not None:
                    print(f"🔍 V31.83 调试: evidence_cards type? {type(raw_evidence)}")
                    if isinstance(raw_evidence, list):
                        print(f"🔍 V31.83 调试: evidence_cards length? {len(raw_evidence)}")
                        if len(raw_evidence) > 0:
                            print(f"🔍 V31.83 调试: first evidence keys? {list(raw_evidence[0].keys()) if isinstance(raw_evidence[0], dict) else type(raw_evidence[0])}")
                if raw_evidence and isinstance(raw_evidence, list) and len(raw_evidence) > 0:
                    from .models import EvidenceCard
                    custom_evidence_cards = []
                    failed_count = 0
                    for ev_dict in raw_evidence:
                        try:
                            card = EvidenceCard(**ev_dict)
                            custom_evidence_cards.append(card)
                        except Exception as e:
                            failed_count += 1
                            if failed_count <= 3:
                                print(f"⚠️  V31.83 调试: EvidenceCard 转换失败: {e}, ev_dict keys: {list(ev_dict.keys()) if isinstance(ev_dict, dict) else type(ev_dict)}")
                    print(f"🔍 V31.83 调试: 转换成功 {len(custom_evidence_cards)} 条，失败 {failed_count} 条")
                    if custom_evidence_cards:
                        print(f"📋 V31.83: 使用 custom_outline 里的证据卡片，共 {len(custom_evidence_cards)} 条（按章节主题搜索的，内容更相关）")
                        warnings.append(f"📋 使用按大纲搜索分配的证据卡片：{len(custom_evidence_cards)} 条（按章节主题搜索，内容更相关）")

        # ── Step 1: 检索 ──
        self._check_cancel(task_id, "检索文献...")
        if custom_evidence_cards is not None:
            # V31.83: 已经有证据卡片了，跳过检索
            paragraphs = []
            warnings.append(f"⏭️  跳过检索（使用按大纲搜索分配的证据卡片）")
        else:
            paragraphs = self._retrieve(
                topic,
                max_papers,
                include_abstracts=include_abstracts,
                selected_paper_ids=selected_paper_ids,
                excluded_paper_ids=excluded_paper_ids,
            )
            if not paragraphs:
                return ReviewOutput(
                    topic=topic,
                    markdown=f"# {topic}\n\n未检索到相关文献。",
                    stats={"total_sentences": 0, "total_evidence": 0},
                    warnings=["未检索到相关文献，请调整主题或增加 max_papers。"],
                )
            warnings.append(f"📚 检索到 {len(paragraphs)} 个相关段落。")

        # ── Step 2: 证据抽取 ──
        self._check_cancel(task_id, "抽取证据...")
        if custom_evidence_cards is not None:
            # V31.83: 已经有证据卡片了，跳过证据抽取
            evidence_cards = custom_evidence_cards
        else:
            evidence_cards = self.extractor.extract_from_paragraphs(paragraphs, topic=topic, language=language)
            # 每篇论文限数
            evidence_cards = self._limit_evidence_per_paper(evidence_cards)
            if not evidence_cards:
                return ReviewOutput(
                    topic=topic,
                    markdown=f"# {topic}\n\n未能从文献中抽取到有效证据。",
                    stats={"total_sentences": 0, "total_evidence": 0},
                    warnings=["证据抽取失败或所有段落均为 boilerplate。"],
                )
        warnings.append(f"🔍 共 {len(evidence_cards)} 条证据卡片。")

        # ── Step 2.5: 全局短 ID 重映射（V25.1）──
        # V31.83: 如果用的是 custom_outline 里的证据卡片，就不要做短 ID 重映射
        # 因为 custom_outline 里的 assigned_evidence_ids 还是原来的长 ID
        if custom_evidence_cards is None:
            # 将长 evidence_id 统一映射为 ev_001, ev_002... 短序号，
            # 避免 paper_id 含空格/特殊字符导致 LLM 引用标记解析失败。
            evidence_cards = self._remap_to_short_ids(evidence_cards)
        evidence_dict = {c.evidence_id: c for c in evidence_cards}

        # ── Step 3: 大纲（V25.2: LLM 大纲生成；V25.8: 支持用户自定义段落级大纲）──
        self._check_cancel(task_id, "生成大纲...")
        if custom_outline is not None:
            # V25.8: 用户自定义段落级大纲（优先级最高）
            from .outline_generator import OutlineGenerator
            outline = OutlineGenerator.from_custom_json(topic, custom_outline, evidence_cards=evidence_cards)
            total_paragraphs = sum(len(s.paragraphs) for s in outline.sections)
            warnings.append(f"📝 使用用户自定义大纲：{len(outline.sections)} 个章节，{total_paragraphs} 个段落。")
        elif outline is None:
            # 自动生成大纲（LLM 优先，规则版 fallback）
            outline = self.outline_generator.generate(topic, evidence_cards, use_communities=True, review_type=review_type, language=language)
            total_paragraphs = sum(len(s.paragraphs) for s in outline.sections)
            warnings.append(f"📋 大纲包含 {len(outline.sections)} 个章节，{total_paragraphs} 个段落。")
        else:
            total_paragraphs = sum(len(s.paragraphs) for s in outline.sections)
            warnings.append(f"📋 使用传入大纲：{len(outline.sections)} 个章节，{total_paragraphs} 个段落。")

        # ── Step 3.5: 关系抽取 + 冲突识别（V25.3）──
        # V31.82: 综述生成不需要关系抽取和冲突检测！这些是问答/分析功能用的，综述跳过！
        # 关系抽取会对196个证据卡片做O(n²)的LLM判定，卡住几小时，完全没必要！
        print(f"⏭️  V31.82: 综述生成跳过关系抽取和冲突检测（这些是问答功能用的）")
        relations = []
        conflicts = []

        # V31.82: 只写正文，不做冲突检测（并行处理也不需要了）
        self._check_cancel(task_id, "撰写正文...")
        self._auto_cite_count = 0  # V25.7: 每次生成前清零自动补引用计数器
        draft = self._write_draft(topic, outline, evidence_dict, review_type=review_type, language=language)

        warnings.append(f"✍️  撰写完成，共 {len(draft.sentences)} 句。")
        if self._auto_cite_count > 0:
            warnings.append(f"🔧 后处理自动补引用 {self._auto_cite_count} 句（从同章节证据中关键词匹配，建议人工复核）。")

        # ── Step 5: 校验 ──
        self._check_cancel(task_id, "校验引用...")
        draft, verify_warnings = self.verifier.verify(draft, use_llm=self.use_llm_verification)
        warnings.extend(verify_warnings)

        # ── Step 6: 输出 Markdown（V25.3: 含研究争议章节）──
        # V25.7: 查询论文元数据，用于多格式参考文献格式化
        paper_metadata_map = self._fetch_paper_metadata(evidence_cards)
        markdown = self._render_markdown(topic, draft, evidence_dict, conflicts=conflicts, paper_metadata_map=paper_metadata_map, citation_style=citation_style, language=language)
        references = self._build_references(evidence_cards, paper_metadata_map=paper_metadata_map, citation_style=citation_style)

        # V25.6: 保存最后一次的 draft 和 evidence_cards，用于前端点击溯源
        self._last_draft = draft
        self._last_evidence_cards = evidence_cards

        return ReviewOutput(
            topic=topic,
            markdown=markdown,
            references=references,
            stats=draft.stats(),
            warnings=warnings,
            relations=[r.model_dump() for r in relations],
            conflicts=[c.model_dump() for c in conflicts],
            review_type=review_type,
        )

    def generate_outline(
        self,
        topic: str,
        max_papers: int = 20,
        review_type: str = "narrative",
        custom_outline: Optional[dict] = None,
        language: str = "en",
        include_abstracts: bool = True,
        selected_paper_ids: Optional[list[str]] = None,
        excluded_paper_ids: Optional[list[str]] = None,
        task_id: Optional[str] = None,  # V26.3: 用于取消任务
    ) -> dict:
        """
        V25.8: 只生成段落级大纲（不撰写），供用户查看和修改。
        V25.9: 支持 language 参数（默认英文）。
        V26.0: 支持包含摘要库、用户选定或剔除论文。
        V26.3: 支持 task_id 参数，可取消任务。

        返回包含：
        - topic: 综述主题
        - outline: 段落级大纲（章节→段落→每段主题→每段分配的论文/证据）
        - evidence_cards: 证据卡片列表（供用户了解每篇论文写了什么）
        - papers: 涉及的论文列表（paper_id + title）
        - stats: 统计信息
        """
        # ── Step 1: 检索 ──
        if task_id:
            from .task_manager import task_manager
            task_manager.update_progress(task_id, "检索文献中...")
        paragraphs = self._retrieve(
            topic,
            max_papers,
            include_abstracts=include_abstracts,
            selected_paper_ids=selected_paper_ids,
            excluded_paper_ids=excluded_paper_ids,
        )

        # V26.3: 检查是否被取消
        if task_id:
            from .task_manager import task_manager
            if task_manager.is_cancelled(task_id):
                raise Exception("Task cancelled by user")

        if not paragraphs:
            return {
                "topic": topic,
                "outline": {"sections": []},
                "evidence_cards": [],
                "papers": [],
                "stats": {"total_paragraphs": 0, "total_evidence": 0, "total_papers": 0},
                "warnings": ["未检索到相关文献。"],
            }

        # ── Step 2: 证据抽取 ──
        if task_id:
            from .task_manager import task_manager
            task_manager.update_progress(task_id, "抽取证据中...")
        evidence_cards = self.extractor.extract_from_paragraphs(paragraphs, topic=topic, language=language)
        evidence_cards = self._limit_evidence_per_paper(evidence_cards)

        # V26.3: 检查是否被取消
        if task_id:
            from .task_manager import task_manager
            if task_manager.is_cancelled(task_id):
                raise Exception("Task cancelled by user")

        if not evidence_cards:
            return {
                "topic": topic,
                "outline": {"sections": []},
                "evidence_cards": [],
                "papers": [],
                "stats": {"total_paragraphs": len(paragraphs), "total_evidence": 0, "total_papers": 0},
                "warnings": ["证据抽取失败或所有段落均为 boilerplate。"],
            }

        # 短 ID 重映射
        evidence_cards = self._remap_to_short_ids(evidence_cards)
        evidence_dict = {c.evidence_id: c for c in evidence_cards}

        # ── Step 3: 生成大纲 ──
        # V26.3: 检查是否被取消
        if task_id:
            from .task_manager import task_manager
            task_manager.update_progress(task_id, "生成大纲中...")
            if task_manager.is_cancelled(task_id):
                raise Exception("Task cancelled by user")

        if custom_outline is not None:
            from .outline_generator import OutlineGenerator
            outline = OutlineGenerator.from_custom_json(topic, custom_outline, evidence_cards=evidence_cards)
        else:
            print(f"📝 开始生成大纲（规则版）...")
            outline = self.outline_generator.generate(topic, evidence_cards, use_communities=True, review_type=review_type, language=language)
            print(f"✅ 大纲生成完成：{len(outline.sections)} 个章节")

        print(f"📚 开始构建论文列表...")
        # V26.1: 构建论文列表 - 从 paragraphs 里提取所有论文，不只是 evidence_cards 里的
        paper_map = {}
        for p in paragraphs:
            pid = p.get("paper_id", "")
            if not pid:
                continue
            src = p.get("source", "full_text")
            if pid not in paper_map:
                paper_map[pid] = {
                    "paper_id": pid,
                    "title": p.get("paper_title", pid),
                    "source": src,
                    "evidence_count": 0,
                    "fulltext_evidence_count": 0,  # V33.17: 全文证据数
                    "abstract_evidence_count": 0,  # V33.17: 摘要证据数
                }
            elif src == "full_text":
                # V33.17: 同一篇论文既有全文段落又有摘要时，论文级 source 标全文
                paper_map[pid]["source"] = "full_text"
        # 统计每篇论文的证据数量（V33.17: 区分全文/摘要）
        for c in evidence_cards:
            if c.paper_id in paper_map:
                paper_map[c.paper_id]["evidence_count"] += 1
                if getattr(c, "source_type", "full_text") == "abstract":
                    paper_map[c.paper_id]["abstract_evidence_count"] += 1
                else:
                    paper_map[c.paper_id]["fulltext_evidence_count"] += 1
        papers = list(paper_map.values())
        paper_ids = list(paper_map.keys())  # V26.1: 保留 paper_ids 变量，兼容后面的代码

        # 构建可序列化的大纲（包含段落主题和分配的论文）
        outline_json = {
            "sections": []
        }
        for sec in outline.sections:
            sec_data = {
                "section_id": sec.section_id,
                "title": sec.title,
                "description": sec.description,
                "assigned_paper_ids": sec.assigned_paper_ids,
                "paragraphs": [],
            }
            for para in sec.paragraphs:
                para_data = {
                    "paragraph_id": para.paragraph_id,
                    "topic": para.topic,
                    "description": para.description,
                    "assigned_paper_ids": para.assigned_paper_ids,
                    "assigned_evidence_ids": para.assigned_evidence_ids,
                }
                sec_data["paragraphs"].append(para_data)
            outline_json["sections"].append(sec_data)

        total_paragraphs = sum(len(s.paragraphs) for s in outline.sections)

        print(f"✅ 大纲生成全部完成：{len(outline.sections)} 个章节，{total_paragraphs} 个段落，{len(paper_map)} 篇论文")

        return {
            "topic": topic,
            "review_type": review_type,
            "outline": outline_json,
            "evidence_cards": [
                {
                    "evidence_id": c.evidence_id,
                    "paper_id": c.paper_id,
                    "content": c.content,
                    "evidence_type": c.evidence_type.value,
                    "section_l1": c.section_l1,
                }
                for c in evidence_cards
            ],
            "papers": papers,
            "stats": {
                "total_paragraphs_retrieved": len(paragraphs),
                "total_evidence": len(evidence_cards),
                "total_papers": len(paper_ids),
                "total_sections": len(outline.sections),
                "total_paragraphs": total_paragraphs,
            },
            "warnings": [
                f"检索到 {len(paragraphs)} 个段落，抽取到 {len(evidence_cards)} 条证据，涉及 {len(paper_ids)} 篇论文。",
                f"生成大纲：{len(outline.sections)} 个章节，{total_paragraphs} 个段落。",
            ],
        }

    # ──────────────────────────────────────────
    # 内部步骤
    # ──────────────────────────────────────────

    def _retrieve(
        self,
        topic: str,
        max_papers: int,
        include_abstracts: bool = True,
        selected_paper_ids: Optional[list[str]] = None,
        excluded_paper_ids: Optional[list[str]] = None,
    ) -> list[dict]:
        """调用检索层获取相关段落。

        V26.0: 支持同时检索全文库和摘要库，支持用户选定或剔除论文。
        """
        if self.retriever is None:
            return []

        try:
            # V31.71: 回退到旧的 self.retriever.retrieve(...)，检索层不改，只改数据层
            result = self.retriever.retrieve(
                query=topic,
                top_paragraphs=max_papers,
                top_figures=0,
            )
            paragraphs = []
            for p in result.get("paragraphs", []):
                paper_id = p.get("paper_id", "")

                # V26.0: 如果用户指定了要剔除的论文，跳过
                if excluded_paper_ids and paper_id in excluded_paper_ids:
                    continue

                # V26.0: 如果用户指定了要选定的论文，只保留这些
                if selected_paper_ids and paper_id not in selected_paper_ids:
                    continue

                paragraphs.append({
                    "para_id": p.get("para_id", ""),
                    "paper_id": paper_id,
                    "text": p.get("text", ""),
                    "section_l1": p.get("section_l1", ""),
                    "page": p.get("page", 0),
                    "paper_title": p.get("paper_title", ""),
                    "source": p.get("source", "full_text"),  # V26.0: 标注来源
                    "source_type": "full_text",  # V33.17: 证据抽取层读这个字段
                })

            # V26.0: 如果需要包含摘要库，也检索摘要库
            # V33.17: 摘要回退 + DOI 去重——摘要命中若对应全文库论文，归到全文 paper_id 名下
            if include_abstracts and hasattr(self.retriever, 'abstract_searcher'):
                try:
                    abstract_results = self.retriever.abstract_searcher.search(
                        topic, top_k=max_papers
                    )
                    doi_map = _get_fulltext_doi_map()  # V33.17
                    for a in abstract_results:
                        # V26.0: 摘要库返回的是 pmid，不是 paper_id
                        paper_id = a.get("paper_id", "") or a.get("pmid", "")

                        # V33.17: DOI 去重——全文库里有同一篇论文时，
                        # 摘要证据合并到全文 paper_id 名下（一篇论文只有一个身份）
                        doi = (a.get("doi", "") or "").strip().lower()
                        if doi and doi in doi_map:
                            paper_id = doi_map[doi]

                        # V26.0: 如果用户指定了要剔除的论文，跳过
                        if excluded_paper_ids and paper_id in excluded_paper_ids:
                            continue

                        # V26.0: 如果用户指定了要选定的论文，只保留这些
                        if selected_paper_ids and paper_id not in selected_paper_ids:
                            continue

                        # V33.17: 避免同一篇论文的摘要重复添加
                        para_id = f"abstract_{a.get('pmid', '') or paper_id}"
                        if any(p["paper_id"] == paper_id and p["para_id"] == para_id for p in paragraphs):
                            continue

                        paragraphs.append({
                            "para_id": para_id,
                            "paper_id": paper_id,
                            "text": a.get("abstract", ""),
                            "section_l1": "Abstract",
                            "page": 0,
                            "paper_title": a.get("title", ""),
                            "source": "abstract",  # V26.0: 标注是摘要
                            "source_type": "abstract",  # V33.17: 证据抽取层读这个字段
                        })
                except Exception as e:
                    print(f"⚠️  摘要库检索失败: {e}")

            print(f"📚 检索到 {len(paragraphs)} 个相关段落")
            return paragraphs
        except Exception as e:
            print(f"⚠️  检索失败: {e}")
            return []

    def _limit_evidence_per_paper(self, cards: list[EvidenceCard]) -> list[EvidenceCard]:
        """每篇论文最多保留 max_evidence_per_paper 条证据（按置信度排序）。"""
        by_paper: dict[str, list[EvidenceCard]] = defaultdict(list)
        for c in cards:
            by_paper[c.paper_id].append(c)

        result = []
        for paper_id, paper_cards in by_paper.items():
            paper_cards.sort(key=lambda c: c.confidence, reverse=True)
            result.extend(paper_cards[:self.max_evidence_per_paper])
        return result

    @staticmethod
    def _remap_to_short_ids(cards: list[EvidenceCard]) -> list[EvidenceCard]:
        """V25.1: 将长 evidence_id 全局重映射为 ev_001, ev_002... 短序号。

        原因：paper_id 可能含空格/特殊字符（如文件名直接当 ID），
        导致 evidence_id 超长且 LLM 撰写时引用标记容易截断/格式错乱，
        校验阶段匹配不上而被误拒。重映射后：
        - LLM 看到的证据 ID 是短序号，写 [ev_001] 不会出错
        - paper_id / para_id 字段保留原始值，用于溯源
        - 输出参考文献时从 card 字段查，不依赖 evidence_id
        """
        for i, card in enumerate(cards):
            card.evidence_id = f"ev_{i + 1:03d}"
        return cards

    def _generate_simple_outline(
        self,
        topic: str,
        evidence_cards: list[EvidenceCard],
    ) -> ReviewOutline:
        """
        生成简单大纲（V25.0 规则版，V25.1 升级为 LLM 大纲生成）。
        按证据类型分组为章节：背景 → 机制 → 事实/方法 → 局限性。
        """
        # 按证据类型分组
        type_groups: dict[EvidenceType, list[EvidenceCard]] = defaultdict(list)
        for c in evidence_cards:
            type_groups[c.evidence_type].append(c)

        sections = []
        order = 0

        # 背景
        if type_groups.get(EvidenceType.BACKGROUND):
            sections.append(ReviewSection(
                section_id=f"sec_{order:02d}",
                title="研究背景",
                description="领域背景与研究意义",
                order=order,
                assigned_evidence_ids=[c.evidence_id for c in type_groups[EvidenceType.BACKGROUND]],
            ))
            order += 1

        # 机制
        if type_groups.get(EvidenceType.MECHANISM):
            sections.append(ReviewSection(
                section_id=f"sec_{order:02d}",
                title="分子机制",
                description="关键分子机制与信号通路",
                order=order,
                assigned_evidence_ids=[c.evidence_id for c in type_groups[EvidenceType.MECHANISM]],
            ))
            order += 1

        # 实验事实
        fact_cards = type_groups.get(EvidenceType.FACT, []) + type_groups.get(EvidenceType.CLAIM, [])
        if fact_cards:
            sections.append(ReviewSection(
                section_id=f"sec_{order:02d}",
                title="实验证据",
                description="关键实验结果与数据",
                order=order,
                assigned_evidence_ids=[c.evidence_id for c in fact_cards],
            ))
            order += 1

        # 方法
        if type_groups.get(EvidenceType.METHOD):
            sections.append(ReviewSection(
                section_id=f"sec_{order:02d}",
                title="研究方法",
                description="主要实验方法与模型系统",
                order=order,
                assigned_evidence_ids=[c.evidence_id for c in type_groups[EvidenceType.METHOD]],
            ))
            order += 1

        # 局限性
        if type_groups.get(EvidenceType.LIMITATION):
            sections.append(ReviewSection(
                section_id=f"sec_{order:02d}",
                title="研究局限与展望",
                description="现有研究的局限性与未来方向",
                order=order,
                assigned_evidence_ids=[c.evidence_id for c in type_groups[EvidenceType.LIMITATION]],
            ))
            order += 1

        # 如果没有任何分组（所有证据都是 fact），创建一个默认章节
        if not sections:
            sections.append(ReviewSection(
                section_id="sec_00",
                title="综述",
                description=f"关于 {topic} 的文献综述",
                order=0,
                assigned_evidence_ids=[c.evidence_id for c in evidence_cards],
            ))

        return ReviewOutline(
            topic=topic,
            sections=sections,
            total_papers=len(set(c.paper_id for c in evidence_cards)),
            total_evidence=len(evidence_cards),
        )

    def _write_draft(
        self,
        topic: str,
        outline: ReviewOutline,
        evidence_dict: dict[str, EvidenceCard],
        review_type: str = "narrative",
        language: str = "en",
    ) -> ReviewDraft:
        """
        撰写综述初稿。V25.0 用 LLM 基于证据卡片写每个章节。
        V25.7: 支持三种综述模板（narrative/comparative/systematic）。
        V25.8: 支持段落级大纲——如果章节有 paragraphs，按段落撰写；否则按章节撰写。
        V25.9: 支持 language 参数（默认英文）。
        """
        all_sentences: list[ReviewSentence] = []
        sent_seq = 0
        # V32.5: 渐进式上下文注入——维护前文摘要，避免章节间重复、保持连贯
        previous_sections_summary = ""

        print(f"✍️  开始撰写正文，共 {len(outline.sections)} 个章节...")
        # V33.4: 证据不足 fallback —— 记录证据不足的章节，用于最终警告
        insufficient_evidence_sections: list[str] = []
        MIN_EVIDENCE_PER_SECTION = 2  # 每章最少证据数，低于此值触发 fallback

        for sec_idx, section in enumerate(outline.sections):
            # V31.8: 不管有没有段落级大纲，都按章节写（减少调用次数）
            section_evidence = [
                evidence_dict[eid] for eid in section.assigned_evidence_ids
                if eid in evidence_dict
            ]
            print(f"  [{sec_idx+1}/{len(outline.sections)}] {section.title[:40]}: {len(section_evidence)} 条证据")

            # V33.4: 证据不足 fallback 机制
            if not section_evidence or len(section_evidence) < MIN_EVIDENCE_PER_SECTION:
                if not section_evidence:
                    print(f"    ⚠️  没有证据，触发 fallback（生成综述性描述）")
                else:
                    print(f"    ⚠️  证据不足（{len(section_evidence)} < {MIN_EVIDENCE_PER_SECTION}），触发 fallback")
                insufficient_evidence_sections.append(section.title)

                # V33.4: 降级生成——基于章节标题和描述生成综述性概述
                # 明确标注"本章直接证据有限"，避免幻觉
                fallback_text = self._generate_fallback_section(
                    section, review_type=review_type, language=language,
                    previous_summary=previous_sections_summary,
                    section_index=sec_idx, total_sections=len(outline.sections),
                )
                if fallback_text and len(fallback_text) > 50:
                    print(f"    ✅ Fallback 生成完成，{len(fallback_text)} 字符")
                    # V33.4: 更新前文摘要
                    section_summary = fallback_text[:200].replace("\n", " ")
                    if previous_sections_summary:
                        previous_sections_summary = (previous_sections_summary + " | " + section_summary)[-800:]
                    else:
                        previous_sections_summary = section_summary

                    # V33.4: fallback 章节不做证据引用关联（因为没有证据）
                    # 直接把整段作为一个句子，标记为"无直接证据"
                    fallback_sentence = ReviewSentence(
                        sentence_id=f"sent_{section.section_id}_0",
                        section_id=section.section_id,
                        text=fallback_text,
                        evidence_ids=[],
                        status=SentenceStatus.UNVERIFIED,
                        verification_note="证据不足 fallback 章节：无直接证据支撑，为综述性概述",
                    )
                    all_sentences.append(fallback_sentence)
                    sent_seq += 1
                continue

            print(f"    正在调用 LLM 撰写此章节...")

            # B5c: 写作-评审-重试的循环已抽到 section_loop（返回最佳尝试）
            def _generate(feedback: str) -> str:
                return self._write_section(
                    section, section_evidence,
                    review_type=review_type, language=language,
                    previous_summary=previous_sections_summary,
                    section_index=sec_idx,
                    total_sections=len(outline.sections),
                    feedback=feedback,
                )

            def _review(text: str):
                return self._review_section(section, text, section_evidence, language=language)

            attempt = write_section_loop(_generate, _review, max_attempts=2)
            section_text = attempt.text
            print(
                f"    ✅ 撰写完成，{len(section_text)} 字符；"
                f"评审 {attempt.score:.0f}/100，尝试 {attempt.attempts} 次"
            )

            # V32.5: 更新前文摘要——截取当前章节前 200 字作为摘要，追加到前文摘要里
            # 为了控制上下文长度，前文摘要最多保留 800 字
            section_summary = section_text[:200].replace("\n", " ")
            if previous_sections_summary:
                previous_sections_summary = (previous_sections_summary + " | " + section_summary)[-800:]
            else:
                previous_sections_summary = section_summary

            sentences = self._split_and_link(
                section_text, section.section_id, section_evidence, sent_seq
            )
            auto_cited = self._auto_cite_sentences(sentences, section_evidence)
            if auto_cited > 0:
                self._auto_cite_count += auto_cited
            all_sentences.extend(sentences)
            sent_seq += len(sentences)

        # V33.4: 保存证据不足的章节列表，供上层调用者获取警告信息
        self._insufficient_evidence_sections = insufficient_evidence_sections
        if insufficient_evidence_sections:
            print(f"\n⚠️  证据不足警告：以下 {len(insufficient_evidence_sections)} 个章节证据不足，已生成综述性概述：")
            for title in insufficient_evidence_sections:
                print(f"    - {title}")
            print("💡  建议：手动为这些章节补充相关文献后重新生成\n")

        return ReviewDraft(
            topic=topic,
            outline=outline,
            sentences=all_sentences,
            evidence_cards=evidence_dict,
        )

    def _generate_fallback_section(
        self,
        section: ReviewSection,
        review_type: str = "narrative",
        language: str = "en",
        previous_summary: str = "",
        section_index: int = 0,
        total_sections: int = 1,
    ) -> str:
        """V33.4: 证据不足时的 fallback 章节生成。

        当章节没有直接证据或证据不足时，不跳过，而是基于章节标题和描述
        生成一段综述性概述，并明确标注"本章直接证据有限"，避免幻觉。

        写作策略：
        1. 明确说明本章直接证据有限，以下为基于相关领域的概述性内容
        2. 基于章节标题和描述，生成该领域的一般性背景知识
        3. 不做具体的实验数据引用（因为没有证据）
        4. 引导读者参考其他章节或进一步查阅文献
        """
        if language.lower() == "en":
            system_prompt = (
                "You are a scientific review writer. When a section has insufficient direct evidence, "
                "write a cautious, general overview based ONLY on the section title and description. "
                "Strict rules:\n"
                "1. Explicitly state that direct evidence for this specific topic is limited\n"
                "2. Write only general background knowledge, no specific experimental data or numbers\n"
                "3. Do NOT cite specific papers or make specific claims that would require evidence\n"
                "4. Suggest that readers consult other sections or further literature for details\n"
                "5. Maintain an academic, cautious tone — avoid overstatement\n"
                "6. Write 150-250 words"
            )

            context_block = ""
            if previous_summary:
                context_block = (
                    f"Previous sections summary (for coherence):\n{previous_summary}\n\n"
                )

            user_prompt = (
                f"## Section with Insufficient Evidence\n\n"
                f"Section title: {section.title}\n"
                f"Section description: {section.description}\n"
                f"Section position: Section {section_index + 1} of {total_sections}\n\n"
                f"{context_block}"
                f"## Important Notice\n"
                f"This section has insufficient direct evidence cards. Write a cautious overview that:\n"
                f"1. Begins by acknowledging the limited direct evidence for this specific topic\n"
                f"2. Provides general background context based on the section title and description\n"
                f"3. Does NOT include specific experimental data, numbers, or paper citations\n"
                f"4. Suggests directions for further reading or references to other sections\n"
                f"5. Maintains academic rigor and avoids unsupported claims\n\n"
                f"Write the section text now (150-250 words)."
            )
        else:
            system_prompt = (
                "你是一个科研综述写作者。当某个章节直接证据不足时，"
                "仅基于章节标题和描述，写一段谨慎的一般性概述。\n"
                "严格规则：\n"
                "1. 明确说明本章针对该具体主题的直接证据有限\n"
                "2. 只写一般性背景知识，不写具体实验数据或数字\n"
                "3. 不引用具体论文，不做出需要证据支撑的具体声明\n"
                "4. 建议读者参考其他章节或进一步查阅文献\n"
                "5. 保持学术、谨慎的语气，避免夸大\n"
                "6. 写 150-250 字"
            )

            context_block = ""
            if previous_summary:
                context_block = f"前文摘要（用于保持连贯）：\n{previous_summary}\n\n"

            user_prompt = (
                f"## 证据不足章节\n\n"
                f"章节标题：{section.title}\n"
                f"章节描述：{section.description}\n"
                f"章节位置：第 {section_index + 1} / {total_sections} 章\n\n"
                f"{context_block}"
                f"## 重要提示\n"
                f"本章直接证据卡片不足。请写一段谨慎的概述：\n"
                f"1. 开头先说明本章针对该具体主题的直接证据有限\n"
                f"2. 基于章节标题和描述，提供一般性背景介绍\n"
                f"3. 不包含具体实验数据、数字或论文引用\n"
                f"4. 建议进一步阅读方向或参考其他章节\n"
                f"5. 保持学术严谨性，避免无依据声明\n\n"
                f"现在开始撰写章节正文（150-250字）。"
            )

        try:
            return self.llm.chat(system_prompt, user_prompt)
        except LLMError as e:
            print(f"⚠️  Fallback 章节 {section.title} 生成失败: {e}")
            # 最终降级：返回一个简单的提示文本
            if language.lower() == "en":
                return (
                    f"### {section.title}\n\n"
                    f"*Note: Direct evidence for this specific topic is currently limited. "
                    f"This section provides general background context only. "
                    f"Readers are encouraged to consult other sections or further literature for detailed information.*\n\n"
                    f"{section.description}\n"
                )
            else:
                return (
                    f"### {section.title}\n\n"
                    f"*注：目前针对该具体主题的直接证据有限。本章仅提供一般性背景介绍。"
                    f"建议读者参考其他章节或进一步查阅文献以获取详细信息。*\n\n"
                    f"{section.description}\n"
                )

    def _collect_paragraph_evidence(
        self,
        paragraph: ReviewParagraph,
        section: ReviewSection,
        evidence_dict: dict[str, EvidenceCard],
    ) -> list[EvidenceCard]:
        """
        V25.8: 收集段落的证据。
        V25.9: 增加第四级回退——无明确分配时使用全部证据（确保综述不为空）。
        优先级：段落分配的证据ID > 段落分配论文的证据 > 章节分配的证据 > 全部证据（兜底）
        """
        # 1. 优先用段落直接分配的证据ID
        if paragraph.assigned_evidence_ids:
            evidence = [
                evidence_dict[eid] for eid in paragraph.assigned_evidence_ids
                if eid in evidence_dict
            ]
            if evidence:
                return evidence

        # 2. 其次用段落分配论文的证据
        if paragraph.assigned_paper_ids:
            evidence = [
                card for card in evidence_dict.values()
                if card.paper_id in paragraph.assigned_paper_ids
            ]
            if evidence:
                return evidence

        # 3. 再次用章节分配的证据
        if section.assigned_evidence_ids:
            evidence = [
                evidence_dict[eid] for eid in section.assigned_evidence_ids
                if eid in evidence_dict
            ]
            if evidence:
                return evidence

        # 4. V25.9 兜底：无任何明确分配时，使用全部证据卡片（每段最多 15 条，避免上下文过长）
        # 这确保即使用户没有手动分配论文，综述也能正常生成
        all_evidence = list(evidence_dict.values())
        if len(all_evidence) > 15:
            # 简单策略：均匀采样，避免每段都用完全相同的前15条
            step = max(1, len(all_evidence) // 15)
            return all_evidence[::step][:15]
        return all_evidence

    def _write_paragraph(
        self,
        paragraph: ReviewParagraph,
        section: ReviewSection,
        evidence: list[EvidenceCard],
        review_type: str = "narrative",
        language: str = "en",
    ) -> str:
        """V25.8: 用 LLM 撰写单个段落（基于段落主题和分配的证据）。V25.9: 支持英文/中文。"""
        # 构建证据上下文
        evidence_text = ""
        for card in evidence:
            evidence_text += f"[{card.evidence_id}] ({card.evidence_type.value}) {card.content}\n"
            if card.original_quote:
                evidence_text += f"  Quote: {card.original_quote[:200]}\n"

        # V25.9: 按语言选择 system prompt 和提示文案
        system_prompt = WRITE_SYSTEM_PROMPT_EN if language.lower() == "en" else WRITE_SYSTEM_PROMPT_ZH

        if language.lower() == "en":
            type_hint = {
                "narrative": "Organize by logical threads, progressing layer by layer, telling the research story clearly.",
                "comparative": "Focus on comparing differences between experimental methods, model systems, and conditions; explicitly state which studies used what methods and reached what different conclusions.",
                "systematic": "Maintain methodological rigor, explicitly describe evidence sources and quality, distinguish facts from inferences, emphasize consistency and differences in evidence.",
            }.get(review_type.lower(), "Organize by logical threads, progressing layer by layer.")

            type_label = {
                "narrative": "Narrative Review",
                "comparative": "Comparative Review",
                "systematic": "Systematic Review",
            }.get(review_type.lower(), "Narrative Review")

            user_prompt = (
                f"Review type: {type_label}\n"
                f"Writing style: {type_hint}\n\n"
                f"Section: {section.title}\n"
                f"Paragraph topic: {paragraph.topic}\n"
                f"Paragraph description: {paragraph.description or '(none)'}\n\n"
                f"Available evidence cards:\n{evidence_text}\n\n"
                f"Based on the above evidence cards, write one paragraph of review text (100-200 words) on the topic \"{paragraph.topic}\". "
                f"Every declarative sentence must end with a [evidence_id] citation marker. "
                f"Write only this paragraph's content, no paragraph title, no other paragraphs."
            )
        else:
            type_hint = {
                "narrative": "按逻辑线索组织，层层递进，像讲故事一样把研究脉络讲清楚。",
                "comparative": "重点对比不同实验方法、模型系统和实验条件之间的差异，明确指出哪些研究用了什么方法、得出了什么不同结论。",
                "systematic": "保持方法学严谨性，明确描述证据来源和质量，区分事实和推断，强调证据的一致性和差异性。",
            }.get(review_type.lower(), "按逻辑线索组织，层层递进。")

            type_label = {
                "narrative": "叙事型综述",
                "comparative": "实验对比型综述",
                "systematic": "系统综述型",
            }.get(review_type.lower(), "叙事型综述")

            user_prompt = (
                f"综述模板类型：{type_label}\n"
                f"写作风格要求：{type_hint}\n\n"
                f"所属章节：{section.title}\n"
                f"段落主题：{paragraph.topic}\n"
                f"段落描述：{paragraph.description or '（无）'}\n\n"
                f"可用证据卡片：\n{evidence_text}\n\n"
                f"请根据以上证据卡片，围绕「{paragraph.topic}」这个主题，撰写一段综述正文（100-200字）。"
                f"每个陈述句末尾必须标注 [证据ID] 引用标记。"
                f"只写这一段的内容，不要写段落标题，不要写其他段落。"
            )

        try:
            return self.llm.chat(system_prompt, user_prompt)
        except Exception as e:
            print(f"⚠️  段落撰写失败（{paragraph.paragraph_id}）: {e}")
            return ""

    def _write_section(
        self,
        section: ReviewSection,
        evidence: list[EvidenceCard],
        review_type: str = "narrative",
        language: str = "en",
        previous_summary: str = "",
        section_index: int = 0,
        total_sections: int = 1,
        feedback: str = "",
    ) -> str:
        """用 LLM 撰写单个章节。
        V25.7: 根据综述模板类型调整写作风格提示。
        V25.9: 支持英文/中文。
        V32.5: 章节类型感知 + 渐进式上下文注入 + 证据-声明矩阵 + 迭代精炼（feedback参数）。
        """
        # B5b: 提示词拼装已抽到 services/review/section_prompts.py
        system_prompt = WRITE_SYSTEM_PROMPT_EN if language.lower() == "en" else WRITE_SYSTEM_PROMPT_ZH
        _, user_prompt = build_write_prompt(
            section,
            evidence,
            review_type=review_type,
            language=language,
            previous_summary=previous_summary,
            feedback=feedback,
            section_index=section_index,
            total_sections=total_sections,
        )

        try:
            return self.llm.chat(system_prompt, user_prompt)
        except LLMError as e:
            print(f"⚠️  章节 {section.title} 撰写失败: {e}")
            # 降级：直接用证据卡片内容拼接
            return "\n".join(f"- {c.content} [{c.evidence_id}]" for c in evidence)

    def _review_section(
        self,
        section: ReviewSection,
        section_text: str,
        evidence: list[EvidenceCard],
        language: str = "en",
    ) -> tuple[float, str]:
        """
        V32.5: 用 LLM 当评审，给章节打分并给出修改建议（迭代精炼 + 评分标准引导）。
        Returns: (score 0-100, revision_suggestions)
        """
        evidence_ids = [c.evidence_id for c in evidence]
        evidence_id_str = ", ".join(evidence_ids[:20])

        if language.lower() == "en":
            system_prompt = (
                "You are a strict academic review reviewer. "
                "Your job is to evaluate the quality of a review section and provide actionable revision suggestions. "
                "Be critical but constructive. Score honestly—do not inflate scores."
            )
            user_prompt = (
                f"## Section Title: {section.title}\n\n"
                f"## Section Text:\n{section_text}\n\n"
                f"## Available Evidence Card IDs: {evidence_id_str}\n\n"
                f"## Evaluation Rubric (score each 0-100, then compute weighted total):\n"
                f"1. Relevance (30%): Is the content directly relevant to the section title? Off-topic content = low score.\n"
                f"2. Evidence Support (30%): Does every claim have evidence support? Are citation markers [ev_xxx] valid and correctly placed? Unsupported claims = low score.\n"
                f"3. Coherence & Logic (20%): Is the content logically organized, flowing smoothly between ideas?\n"
                f"4. Academic Writing (10%): Is the language academic, precise, and well-structured?\n"
                f"5. No Unsupported Speculation (10%): Does the text avoid making claims not backed by the evidence?\n\n"
                f"## Output Format (strictly follow this):\n"
                f"SCORE: [total score 0-100]\n"
                f"ISSUES:\n"
                f"- [specific issue 1]\n"
                f"- [specific issue 2]\n"
                f"SUGGESTIONS:\n"
                f"- [actionable revision suggestion 1]\n"
                f"- [actionable revision suggestion 2]\n"
            )
        else:
            system_prompt = (
                "你是一位严格的学术综述评审专家。"
                "你的任务是评估综述章节的质量，并给出可执行的修改建议。"
                "要批判性但有建设性。诚实地打分——不要虚高分数。"
            )
            user_prompt = (
                f"## 章节标题：{section.title}\n\n"
                f"## 章节正文：\n{section_text}\n\n"
                f"## 可用证据卡片ID：{evidence_id_str}\n\n"
                f"## 评分标准（每项 0-100 分，然后计算加权总分）：\n"
                f"1. 相关性（30%）：内容是否跟章节标题直接相关？跑题内容=低分。\n"
                f"2. 证据支撑（30%）：每个声明是否都有证据支撑？引用标记 [ev_xxx] 是否有效、位置是否正确？无证据支撑的声明=低分。\n"
                f"3. 连贯与逻辑（20%）：内容是否逻辑清晰、观点之间过渡流畅？\n"
                f"4. 学术写作（10%）：语言是否学术、精确、结构良好？\n"
                f"5. 无无依据推测（10%）：文本是否避免做出没有证据支撑的声明？\n\n"
                f"## 输出格式（严格遵守）：\n"
                f"分数：[总分 0-100]\n"
                f"问题：\n"
                f"- [具体问题1]\n"
                f"- [具体问题2]\n"
                f"建议：\n"
                f"- [可执行的修改建议1]\n"
                f"- [可执行的修改建议2]\n"
            )

        try:
            review_result = self.llm.chat(system_prompt, user_prompt)
            # 解析分数
            import re
            score_match = re.search(r'(?:SCORE|分数)[：:]\s*(\d+)', review_result, re.IGNORECASE)
            if score_match:
                score = float(score_match.group(1))
            else:
                # 降级：给一个默认分数
                score = 70.0
            return score, review_result
        except Exception as e:
            print(f"⚠️  评审失败: {e}")
            return 70.0, ""  # 评审失败时给默认分数，不阻塞流程



# Compatibility re-exports: routes/tests historically import these from here.
from .paper_assignment import (  # noqa: E402,F401
    _get_fulltext_doi_map,
    _paper_titles,
    _research_db_path,
    _title_recall_limits,
    assign_papers_to_outline,
    search_and_assign_papers,
)
