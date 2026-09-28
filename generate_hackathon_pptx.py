"""
Generates an elite, dark-mode 16:9 widescreen PowerPoint presentation (PPTX)
tailored specifically for Top Hackathon Judges showcasing the Social Sherlock
System Architecture, Technical Innovations, and Proved Capabilities.
Includes:
- Dual Ingestion Trigger: On-Demand Analyst Query + 24/7 Auto-Fetching Trend Radar
- Human Approval Gate (Responsible AI HITL)
- Tri-Mode Ingestion (Mode A: Rapid Intel, Mode B: 90D Slicer, Mode C: Osam Stealth Fleet)
- Fine-Tuned DeBERTa-v3 NLP Engine (5-Axis Emotion Vector, Sarcasm Inversion, Toxicity)
- Multimodal Engine: Whisper (Audio STT) + Qwen 3-VL 4B (VLM for Video & Meme OCR)
- Cognitive Forensics with exact Mathematical Definitions (s_i, W_i, E_vector, t_1/2, dN/dt)
- Hybrid Near-Duplicate Detection (SimHash + Qdrant Embeddings + MD5)
- Graph Coordinated Edges (Co-posting Delta t <= 15s, Shared Text, Mentions)
- WebSockets/SSE Streaming (Zero Polling)
- Operational Deliverables (What the Analyst Gets)
"""

import sys
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

def create_deck(output_path="E:\\social_sherlock\\Social_Sherlock_Hackathon_Architecture.pptx"):
    prs = Presentation()
    # 16:9 Widescreen dimensions
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]  # completely blank

    # Color Palette (Dark Theme / Cyber Defense Grade)
    BG_DARK = RGBColor(10, 14, 23)         # #0A0E17 Deep Navy/Black
    CARD_BG = RGBColor(19, 26, 42)         # #131A2A Slate Card
    CARD_BORDER = RGBColor(38, 52, 84)     # #263454 Border
    CYAN_ACCENT = RGBColor(56, 189, 248)   # #38BDF8 Electric Sky/Cyan
    EMERALD_GREEN = RGBColor(52, 211, 153) # #34D399 Emerald
    AMBER_GOLD = RGBColor(251, 191, 36)    # #FBBF24 Amber Warning
    ROSE_ACCENT = RGBColor(244, 63, 94)    # #F43F5E Threat Red
    PURPLE_ACCENT = RGBColor(168, 85, 247) # #A855F7 Violet
    TEXT_WHITE = RGBColor(248, 250, 252)   # #F8FAFC Crisp White
    TEXT_MUTED = RGBColor(148, 163, 184)   # #94A3B8 Cool Gray

    def set_bg(slide):
        bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
        bg.fill.solid()
        bg.fill.fore_color.rgb = BG_DARK
        bg.line.fill.background()
        return bg

    def add_header(slide, title_text, category_badge="SYSTEM ARCHITECTURE // HACKATHON JURY SHOWCASE"):
        badge = slide.shapes.add_textbox(Inches(0.8), Inches(0.22), Inches(11.7), Inches(0.25))
        tf_b = badge.text_frame
        tf_b.word_wrap = True
        tf_b.margin_left = tf_b.margin_top = tf_b.margin_right = tf_b.margin_bottom = 0
        p_b = tf_b.paragraphs[0]
        p_b.text = category_badge.upper()
        p_b.font.size = Pt(9)
        p_b.font.bold = True
        p_b.font.color.rgb = CYAN_ACCENT

        title_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.44), Inches(11.7), Inches(0.45))
        tf_t = title_box.text_frame
        tf_t.word_wrap = True
        tf_t.margin_left = tf_t.margin_top = tf_t.margin_right = tf_t.margin_bottom = 0
        p_t = tf_t.paragraphs[0]
        p_t.text = title_text
        p_t.font.size = Pt(17)
        p_t.font.bold = True
        p_t.font.color.rgb = TEXT_WHITE

    # -------------------------------------------------------------------------
    # SLIDE 1: Title Slide (High Impact, Dark Cyber Terminal Aesthetic)
    # -------------------------------------------------------------------------
    slide1 = prs.slides.add_slide(blank_layout)
    set_bg(slide1)

    top_bar = slide1.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.1))
    top_bar.fill.solid()
    top_bar.fill.fore_color.rgb = CYAN_ACCENT
    top_bar.line.fill.background()

    t_box = slide1.shapes.add_textbox(Inches(1.0), Inches(1.8), Inches(11.3), Inches(3.2))
    tf1 = t_box.text_frame
    tf1.word_wrap = True

    p0 = tf1.paragraphs[0]
    p0.text = "NATIONAL CYBER-OSINT & MULTIMODAL FORENSICS PLATFORM"
    p0.font.size = Pt(13)
    p0.font.bold = True
    p0.font.color.rgb = CYAN_ACCENT
    p0.space_after = Pt(14)

    p1 = tf1.add_paragraph()
    p1.text = "SOCIAL SHERLOCK // TRINETRA"
    p1.font.size = Pt(44)
    p1.font.bold = True
    p1.font.color.rgb = TEXT_WHITE
    p1.space_after = Pt(12)

    p2 = tf1.add_paragraph()
    p2.text = "Autonomous 24/7 Trend Radar, Fine-Tuned DeBERTa-v3 NLP, and 90-Day Deep Historical Narrative Slicing"
    p2.font.size = Pt(16)
    p2.font.color.rgb = TEXT_MUTED

    stats = [
        ("24/7 AUTO-FETCH", "Autonomous Trend Radar (Z >= 3.0)", CYAN_ACCENT),
        ("DeBERTa-v3 NLP", "Fine-Tuned 5-Axis Emotion Vector", EMERALD_GREEN),
        ("MULTIMODAL VLM", "Whisper Audio + Qwen 3-VL 4B Vision", AMBER_GOLD),
        ("LIVE VERIFIED", "19 Investigations / 1.1k+ Posts Indexed", PURPLE_ACCENT),
    ]

    card_w = Inches(2.68)
    card_h = Inches(1.3)
    start_x = Inches(1.0)
    y_pos = Inches(5.4)
    gap = Inches(0.2)

    for i, (metric, label, color) in enumerate(stats):
        x = start_x + i * (card_w + gap)
        box = slide1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y_pos, card_w, card_h)
        box.fill.solid()
        box.fill.fore_color.rgb = CARD_BG
        box.line.color.rgb = CARD_BORDER
        box.line.width = Pt(1)

        tf = box.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p_m = tf.paragraphs[0]
        p_m.text = metric
        p_m.font.size = Pt(14)
        p_m.font.bold = True
        p_m.font.color.rgb = color
        p_m.space_after = Pt(4)

        p_l = tf.add_paragraph()
        p_l.text = label
        p_l.font.size = Pt(9.5)
        p_l.font.color.rgb = TEXT_MUTED

    # -------------------------------------------------------------------------
    # SLIDE 2: THE REFINED "TO THE POINT" ARCHITECTURE DIAGRAM (DEFENSIBLE)
    # -------------------------------------------------------------------------
    slide2 = prs.slides.add_slide(blank_layout)
    set_bg(slide2)
    add_header(slide2, "End-to-End System Architecture: Front Door to Analyst Intelligence", "TO THE POINT // MULTIMODAL FORENSICS JURY FOCUS")

    # STAGE 0 & 1: DUAL FRONT DOOR + HUMAN APPROVAL GATE (Top Row)
    # Box 1A: On-Demand Topic Input
    box_topic = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(0.92), Inches(3.6), Inches(0.68))
    box_topic.fill.solid()
    box_topic.fill.fore_color.rgb = CARD_BG
    box_topic.line.color.rgb = CYAN_ACCENT
    box_topic.line.width = Pt(1.2)
    tf = box_topic.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.12)
    tf.margin_top = Inches(0.06)
    p = tf.paragraphs[0]
    p.text = "0A. ON-DEMAND ANALYST ENTRY"
    p.font.size = Pt(8.5)
    p.font.bold = True
    p.font.color.rgb = CYAN_ACCENT
    p2 = tf.add_paragraph()
    p2.text = "Ad-Hoc Topic / Target Query Dispatch"
    p2.font.size = Pt(8)
    p2.font.color.rgb = TEXT_WHITE

    # Box 1B: 24/7 Auto-Fetching Trend Radar
    box_radar = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(4.6), Inches(0.92), Inches(4.3), Inches(0.68))
    box_radar.fill.solid()
    box_radar.fill.fore_color.rgb = CARD_BG
    box_radar.line.color.rgb = AMBER_GOLD
    box_radar.line.width = Pt(1.2)
    tf = box_radar.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.12)
    tf.margin_top = Inches(0.06)
    p = tf.paragraphs[0]
    p.text = "0B. 24/7 AUTO-FETCHING TREND RADAR"
    p.font.size = Pt(8.5)
    p.font.bold = True
    p.font.color.rgb = AMBER_GOLD
    p2 = tf.add_paragraph()
    p2.text = "Continuous Crawler • Rolling Z-Score (Z>=3.0) Alert"
    p2.font.size = Pt(8)
    p2.font.color.rgb = TEXT_WHITE

    # Box 1C: Human Approval Gate (Responsible AI)
    box_hitl = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(9.1), Inches(0.92), Inches(3.43), Inches(0.68))
    box_hitl.fill.solid()
    box_hitl.fill.fore_color.rgb = CARD_BG
    box_hitl.line.color.rgb = EMERALD_GREEN
    box_hitl.line.width = Pt(1.5)
    tf = box_hitl.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.12)
    tf.margin_top = Inches(0.06)
    p = tf.paragraphs[0]
    p.text = "1. HUMAN APPROVAL GATE (HITL)"
    p.font.size = Pt(8.5)
    p.font.bold = True
    p.font.color.rgb = EMERALD_GREEN
    p2 = tf.add_paragraph()
    p2.text = "Entity Disambiguation & Target Confirmation"
    p2.font.size = Pt(8)
    p2.font.color.rgb = TEXT_WHITE

    # STAGE 2: TRI-MODE INGESTION SWARM (Modes A, B, C)
    ing_cards = [
        ("MODE A: RAPID INTEL ENGINE", "• Google News RSS & Reddit Stream\n• Flash Triage Latency: < 10s T0\n• Real-Time Threat Signal Spikes", CYAN_ACCENT),
        ("MODE B: 90D TEMPORAL SLICER", "• 13 Weekly Micro-Partitions\n• Date-Bounded Queries (after/bef)\n• asyncio.Semaphore(3) Throttled", AMBER_GOLD),
        ("MODE C: OSAM STEALTH FLEET", "• Headless Anti-Bot Playwright Swarm\n• 7 Auth Personas (Cookie Rotation)\n• Nested Comments + Video/Audio Stream", EMERALD_GREEN),
    ]
    w_card = Inches(3.75)
    h_card = Inches(0.95)
    gap_card = Inches(0.24)
    y_ing = Inches(1.68)

    for i, (title, bullets, col) in enumerate(ing_cards):
        x = Inches(0.8) + i * (w_card + gap_card)
        box = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y_ing, w_card, h_card)
        box.fill.solid()
        box.fill.fore_color.rgb = CARD_BG
        box.line.color.rgb = col
        box.line.width = Pt(1.2)
        tf = box.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.15)
        tf.margin_top = Inches(0.06)
        p0 = tf.paragraphs[0]
        p0.text = "2. " + title
        p0.font.size = Pt(9)
        p0.font.bold = True
        p0.font.color.rgb = col
        p0.space_after = Pt(1)
        for b in bullets.split("\n"):
            pb = tf.add_paragraph()
            pb.text = b
            pb.font.size = Pt(8)
            pb.font.color.rgb = TEXT_WHITE

    # STAGE 3: C2 API GATEWAY
    y_gw = Inches(2.72)
    gw_box = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), y_gw, Inches(11.73), Inches(0.44))
    gw_box.fill.solid()
    gw_box.fill.fore_color.rgb = CARD_BG
    gw_box.line.color.rgb = TEXT_WHITE
    gw_box.line.width = Pt(1.2)
    tf_gw = gw_box.text_frame
    tf_gw.vertical_anchor = MSO_ANCHOR.MIDDLE
    p_gw = tf_gw.paragraphs[0]
    p_gw.alignment = PP_ALIGN.CENTER
    p_gw.text = "3. C2 API GATEWAY (:8000)  [FastAPI Core • Cache-Aside (<200ms Hit) • AsyncPG Pool • Full-Duplex WebSockets & SSE (Zero Polling)]"
    p_gw.font.size = Pt(9)
    p_gw.font.bold = True
    p_gw.font.color.rgb = TEXT_WHITE

    # STAGE 4: COGNITIVE FORENSICS, DeBERTa-v3 NLP & MULTIMODAL ENGINES
    cog_cards = [
        ("ASTROTURF BOTNET DETECTOR", "• Formula: S_org = Σ(Wi*si)/ΣWi\n• Bot Discount Wi <= 0.15\n• Hybrid Dups: SimHash(h<=3) + Qdrant", AMBER_GOLD),
        ("FINE-TUNED DeBERTa-v3 NLP", "• 5-Axis Emotion: [Supp,Agst,Exct,Anx,Sarc]\n• Sarcasm Flip: S' = -1 * |s_text| (🤡💀🧢)\n• Toxicity & Hostility Score [0.0 - 1.0]", ROSE_ACCENT),
        ("MULTIMODAL & TEMPORAL ENGINE", "• Whisper Audio Speech-to-Text Transcribe\n• Qwen 3-VL (4B): Meme OCR & Video Forensics\n• Velocity dN/dt + Half-Life t_1/2 = ln2/λ", PURPLE_ACCENT),
    ]
    y_cog = Inches(3.26)
    h_cog = Inches(1.15)

    for i, (title, bullets, col) in enumerate(cog_cards):
        x = Inches(0.8) + i * (w_card + gap_card)
        box = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y_cog, w_card, h_cog)
        box.fill.solid()
        box.fill.fore_color.rgb = CARD_BG
        box.line.color.rgb = col
        box.line.width = Pt(1.2)
        tf = box.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.15)
        tf.margin_top = Inches(0.06)
        p0 = tf.paragraphs[0]
        p0.text = "4. " + title
        p0.font.size = Pt(9)
        p0.font.bold = True
        p0.font.color.rgb = col
        p0.space_after = Pt(1)
        for b in bullets.split("\n"):
            pb = tf.add_paragraph()
            pb.text = b
            pb.font.size = Pt(8)
            pb.font.color.rgb = TEXT_WHITE

    # STAGE 5: SOVEREIGN TRI-DB STORAGE
    db_cards = [
        ("POSTGRESQL 16 ENTERPRISE", "• Relational Dossier Master (ACID)\n• Full Post & Comment JSONB Vault\n• Cryptographic Evidence Trail", CYAN_ACCENT),
        ("FALKORDB GRAPH ENGINE", "• Cypher Graph Engine (:6379)\n• Louvain on Coordinated Edges:\n  (Δt <= 15s, SimHash, Co-Retweet)", PURPLE_ACCENT),
        ("QDRANT VECTOR DATABASE", "• 384-Dim all-MiniLM-L6-v2 Embeddings\n• HNSW Cosine Distance Index (<15ms)\n• Contextual Threat Synthesis & RAG", EMERALD_GREEN),
    ]
    y_db = Inches(4.52)
    h_db = Inches(0.98)

    for i, (title, bullets, col) in enumerate(db_cards):
        x = Inches(0.8) + i * (w_card + gap_card)
        box = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y_db, w_card, h_db)
        box.fill.solid()
        box.fill.fore_color.rgb = CARD_BG
        box.line.color.rgb = col
        box.line.width = Pt(1.2)
        tf = box.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.15)
        tf.margin_top = Inches(0.06)
        p0 = tf.paragraphs[0]
        p0.text = "5. " + title
        p0.font.size = Pt(9)
        p0.font.bold = True
        p0.font.color.rgb = col
        p0.space_after = Pt(1)
        for b in bullets.split("\n"):
            pb = tf.add_paragraph()
            pb.text = b
            pb.font.size = Pt(8)
            pb.font.color.rgb = TEXT_WHITE

    # STAGE 6: COMMAND HUD & DELIVERABLES (Bottom Row)
    y_del = Inches(5.62)
    del_box = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), y_del, Inches(11.73), Inches(0.88))
    del_box.fill.solid()
    del_box.fill.fore_color.rgb = CARD_BG
    del_box.line.color.rgb = EMERALD_GREEN
    del_box.line.width = Pt(1.5)
    tf_del = del_box.text_frame
    tf_del.word_wrap = True
    tf_del.margin_left = Inches(0.15)
    tf_del.margin_top = Inches(0.06)

    p_d0 = tf_del.paragraphs[0]
    p_d0.text = "6. OUTPUT // WHAT THE ANALYST GETS (EXECUTIVE COMMAND HUD :5173)"
    p_d0.font.size = Pt(9.5)
    p_d0.font.bold = True
    p_d0.font.color.rgb = EMERALD_GREEN

    p_d1 = tf_del.add_paragraph()
    p_d1.text = "• Flagged Bot Accounts (W_i <= 0.15)  • 90-Day 5-Axis Emotion Fluctuation Curves  • Coordinated Botnet Ring Graph (FalkorDB Louvain)"
    p_d1.font.size = Pt(8.5)
    p_d1.font.bold = True
    p_d1.font.color.rgb = TEXT_WHITE

    p_d2 = tf_del.add_paragraph()
    p_d2.text = "• Multimodal Threat Intelligence (Whisper Transcripts & Qwen 3-VL Meme OCR)  • Declassified Evidence Dossier PDF (Legal Chain of Custody)"
    p_d2.font.size = Pt(8.5)
    p_d2.font.color.rgb = CYAN_ACCENT

    # STAGE 7: FORMULA DEFINITIONS FOOTER
    y_foot = Inches(6.62)
    foot_box = slide2.shapes.add_textbox(Inches(0.8), y_foot, Inches(11.73), Inches(0.55))
    tf_foot = foot_box.text_frame
    tf_foot.word_wrap = True
    tf_foot.margin_left = tf_foot.margin_right = tf_foot.margin_top = tf_foot.margin_bottom = 0
    p_f = tf_foot.paragraphs[0]
    p_f.text = "MATH LEGEND: s_i = Sentiment [-1,+1] | W_i = Authenticity weight [0,1] | S_org = Bot-discounted consensus | E = 5-axis emotion vector | v = dN/dt (posts/hr) | t_1/2 = ln2/λ = viral half-life (hrs)"
    p_f.font.size = Pt(7.8)
    p_f.font.color.rgb = TEXT_MUTED

    # -------------------------------------------------------------------------
    # SLIDE 3: The Operational Problem & The Hackathon Gap
    # -------------------------------------------------------------------------
    slide3 = prs.slides.add_slide(blank_layout)
    set_bg(slide3)
    add_header(slide3, "The Operational Problem: Why Traditional Social Listening Fails", "OPERATIONAL GAP & VALUE PROPOSITION")

    cards_data = [
        ("1. COMMERCIAL API WALLS", ROSE_ACCENT, [
            "Commercial platforms (X, Meta, Telegram, Reddit) restrict or paywall APIs.",
            "Rate-limits sever investigations mid-scrape; opaque platform throttling.",
            "SHERLOCK FIX: Mode A/B/C Multi-persona stealth browser pool (Osam) + zero API fees."
        ]),
        ("2. ASTROTURFING BLINDNESS", AMBER_GOLD, [
            "Standard sentiment tools tally raw likes/reposts without verifying authenticity.",
            "State-sponsored botnets fabricate artificial consensus (CIB / FIMI).",
            "SHERLOCK FIX: Mathematical Organic Credibility Weighting (W_i) discounts bot swarms."
        ]),
        ("3. SARCASM, TOXICITY & EMOJIS", CYAN_ACCENT, [
            "Traditional NLP marks praise terms with mocking emojis (🤡, 💀, 🧢) as positive.",
            "Vernacular Hinglish and Gen-Z sarcasm completely misleads decision-makers.",
            "SHERLOCK FIX: Fine-Tuned DeBERTa-v3 NLP + Emoji Dissonance Inversion (conf >= 0.55)."
        ]),
        ("4. 90-DAY TIME & MULTIMODAL BLIND SPOT", PURPLE_ACCENT, [
            "Tools only see live snapshots (last 24 hours); fail to trace narrative origins.",
            "Visual propaganda, memes, and audio podcasts are completely ignored by text scrapers.",
            "SHERLOCK FIX: Mode B 13-week slicer + Whisper audio + Qwen 3-VL (4B) VLM forensics."
        ])
    ]

    card_w2 = Inches(5.6)
    card_h2 = Inches(2.55)
    xs = [Inches(0.8), Inches(6.8)]
    ys = [Inches(1.5), Inches(4.35)]

    for idx, (title, color, bullets) in enumerate(cards_data):
        cx = xs[idx % 2]
        cy = ys[idx // 2]
        cbox = slide3.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, cx, cy, card_w2, card_h2)
        cbox.fill.solid()
        cbox.fill.fore_color.rgb = CARD_BG
        cbox.line.color.rgb = color
        cbox.line.width = Pt(1.5)

        ctf = cbox.text_frame
        ctf.word_wrap = True
        ctf.margin_left = ctf.margin_right = Inches(0.2)
        ctf.margin_top = Inches(0.15)

        cp0 = ctf.paragraphs[0]
        cp0.text = title
        cp0.font.size = Pt(13)
        cp0.font.bold = True
        cp0.font.color.rgb = color
        cp0.space_after = Pt(8)

        for b in bullets:
            bp = ctf.add_paragraph()
            bp.text = "• " + b
            bp.font.size = Pt(10)
            bp.font.color.rgb = TEXT_WHITE if "SHERLOCK FIX" in b else TEXT_MUTED
            if "SHERLOCK FIX" in b:
                bp.font.bold = True
            bp.space_after = Pt(4)

    # -------------------------------------------------------------------------
    # SLIDE 4: Mode B 90-Day Temporal Slicer & Ingestion Swarm
    # -------------------------------------------------------------------------
    slide4 = prs.slides.add_slide(blank_layout)
    set_bg(slide4)
    add_header(slide4, "Mode B: 90-Day Deep Historical Narrative Slicer", "DEEP-TIME HARVESTING INNOVATION")

    l_box = slide4.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.45), Inches(5.7), Inches(5.4))
    l_box.fill.solid()
    l_box.fill.fore_color.rgb = CARD_BG
    l_box.line.color.rgb = CARD_BORDER
    ltf4 = l_box.text_frame
    ltf4.word_wrap = True
    ltf4.margin_left = ltf4.margin_right = Inches(0.25)
    ltf4.margin_top = Inches(0.2)

    p = ltf4.paragraphs[0]
    p.text = "HOW MODE B OVERCOMES PLATFORM CAPS"
    p.font.size = Pt(13)
    p.font.bold = True
    p.font.color.rgb = AMBER_GOLD
    p.space_after = Pt(10)

    points = [
        ("The Technical Challenge", "Scraping 3 months of historical chatter continuously triggers platform rate limits, memory leaks, and browser pagination timeouts."),
        ("Micro-Window Partitioning", "Divides 90 days into 13 discrete weekly sub-queries: [Day -90..-83], [Day -83..-76] ... [Day -7..0]."),
        ("Date-Bounded Operators", "Leverages platform date syntax (after:YYYY-MM-DD before:YYYY-MM-DD) and epoch timestamp filters for exact time fencing."),
        ("Throttled Concurrency", "Governed by asyncio.Semaphore(3) with randomized Gaussian delays (0.8s - 2.4s) to mimic human browsing and prevent IP blocks."),
        ("Deduplication Engine", "In-flight canonical key hashing ((platform, post_id), URL canonicalization) discards duplicates across overlapping windows.")
    ]

    for title, desc in points:
        p_t = ltf4.add_paragraph()
        p_t.text = "• " + title + ":"
        p_t.font.size = Pt(11)
        p_t.font.bold = True
        p_t.font.color.rgb = CYAN_ACCENT
        
        p_d = ltf4.add_paragraph()
        p_d.text = "  " + desc
        p_d.font.size = Pt(10)
        p_d.font.color.rgb = TEXT_MUTED
        p_d.space_after = Pt(6)

    r_box = slide4.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.8), Inches(1.45), Inches(5.7), Inches(5.4))
    r_box.fill.solid()
    r_box.fill.fore_color.rgb = CARD_BG
    r_box.line.color.rgb = CARD_BORDER
    rtf4 = r_box.text_frame
    rtf4.word_wrap = True
    rtf4.margin_left = rtf4.margin_right = Inches(0.25)
    rtf4.margin_top = Inches(0.2)

    rp = rtf4.paragraphs[0]
    rp.text = "13-WEEK CHRONOLOGICAL PARTITION MATRIX"
    rp.font.size = Pt(13)
    rp.font.bold = True
    rp.font.color.rgb = EMERALD_GREEN
    rp.space_after = Pt(10)

    slices = [
        ("Slice 01-03 [Day -90 to -70]", "DuckDuckGo & Reddit archive seed detection", CYAN_ACCENT),
        ("Slice 04-06 [Day -70 to -50]", "First inflection point & narrative propagation", CYAN_ACCENT),
        ("Slice 07-09 [Day -50 to -30]", "Mainstream press hop & viral acceleration", AMBER_GOLD),
        ("Slice 10-12 [Day -30 to -10]", "Astroturf botnet brigading & comment flooding", ROSE_ACCENT),
        ("Slice 13    [Day -10 to T-0]", "Current discourse, half-life decay & Dossier", EMERALD_GREEN),
    ]

    for title, desc, col in slices:
        sp_t = rtf4.add_paragraph()
        sp_t.text = "█ " + title
        sp_t.font.size = Pt(11)
        sp_t.font.bold = True
        sp_t.font.color.rgb = col

        sp_d = rtf4.add_paragraph()
        sp_d.text = "   " + desc
        sp_d.font.size = Pt(10)
        sp_d.font.color.rgb = TEXT_WHITE
        sp_d.space_after = Pt(8)

    res_p = rtf4.add_paragraph()
    res_p.text = "EMPIRICALLY VERIFIED IN PRODUCTION: Captured 32 validated posts, 19 news wires, and 30-point emotion timeline with zero failures."
    res_p.font.size = Pt(10)
    res_p.font.bold = True
    res_p.font.color.rgb = CYAN_ACCENT

    # -------------------------------------------------------------------------
    # SLIDE 5: Cognitive Forensics & Mathematical Models
    # -------------------------------------------------------------------------
    slide5 = prs.slides.add_slide(blank_layout)
    set_bg(slide5)
    add_header(slide5, "Cognitive & Mathematical Forensics: Under The Hood", "MATHEMATICAL FORMULATIONS // RIGOR FOR JUDGES")

    math_cards = [
        ("1. ASTROTURF CREDIBILITY WEIGHTING (W_i)", AMBER_GOLD, [
            "Formula: S_organic = Sum(W_i * s_i) / Sum(W_i)",
            "Definitions: s_i = Sentiment [-1,+1], W_i = (1 - BotProb) * Entropy * Age",
            "Identifies coordinated botnets; discounts spam comments to W_i <= 0.15.",
            "Hybrid Near-Dup: SimHash (h<=3) + Qdrant 384-Dim Cosine (>=0.88) + MD5."
        ]),
        ("2. FINE-TUNED DeBERTa-v3 NLP ENGINE", ROSE_ACCENT, [
            "5-Axis Emotion Vector: [Supportive, Against, Excitement, Anxiety, Sarcasm]",
            "Dissonance Index = |Sentiment_Text - Sentiment_Emoji|",
            "Trigger: Praise text with mocking emojis (🤡, 💀, 🧢) flips sentiment: S' = -1 * S.",
            "Toxicity Scoring: Blends fine-tuned DeBERTa embeddings, negative vectors & hostility."
        ]),
        ("3. MULTIMODAL FORENSICS (WHISPER + QWEN 3-VL)", PURPLE_ACCENT, [
            "Audio Engine: Whisper speech-to-text transcribes video & podcast dialogue.",
            "Vision Engine: Qwen 3-VL (4B) performs on-premise meme OCR & keyframe forensics.",
            "Fused Analysis: Correlates video visuals, spoken words & text comments."
        ]),
        ("4. TEMPORAL VELOCITY, HALF-LIFE & PRIVACY", CYAN_ACCENT, [
            "Velocity v(t) = dN/dt across discrete hourly buckets (posts/hour).",
            "Inflection Changepoint: Detected when second derivative d^2N/dt^2 > 2.5 * sigma.",
            "Viral Half-Life Model: N(t) = N_peak * e^(-lambda * t) => t_1/2 = ln(2) / lambda.",
            "Privacy: k-Anonymity (k >= 5) prevents citizen re-identification in demographics."
        ])
    ]

    for idx, (title, color, bullets) in enumerate(math_cards):
        cx = xs[idx % 2]
        cy = ys[idx // 2]
        cbox = slide5.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, cx, cy, card_w2, card_h2)
        cbox.fill.solid()
        cbox.fill.fore_color.rgb = CARD_BG
        cbox.line.color.rgb = color
        cbox.line.width = Pt(1.5)

        ctf = cbox.text_frame
        ctf.word_wrap = True
        ctf.margin_left = ctf.margin_right = Inches(0.2)
        ctf.margin_top = Inches(0.15)

        cp0 = ctf.paragraphs[0]
        cp0.text = title
        cp0.font.size = Pt(12)
        cp0.font.bold = True
        cp0.font.color.rgb = color
        cp0.space_after = Pt(6)

        for b in bullets:
            bp = ctf.add_paragraph()
            bp.text = "• " + b
            bp.font.size = Pt(9.5)
            bp.font.color.rgb = TEXT_WHITE if "Formula:" in b or "Trigger:" in b or "Definitions:" in b else TEXT_MUTED
            if "Formula:" in b or "Definitions:" in b:
                bp.font.bold = True
                bp.font.color.rgb = CYAN_ACCENT
            bp.space_after = Pt(3)

    # -------------------------------------------------------------------------
    # SLIDE 6: Sovereign Tri-Database Architecture
    # -------------------------------------------------------------------------
    slide6 = prs.slides.add_slide(blank_layout)
    set_bg(slide6)
    add_header(slide6, "Sovereign Tri-Database Persistence: Purpose-Built Storage", "DATA PERSISTENCE & AIR-GAPPED VAULT")

    db_cards_data = [
        ("POSTGRESQL 16 ENTERPRISE VAULT", CYAN_ACCENT, [
            "ROLE: ACID Relational Master Store & Audit Trail",
            "PORT: 5436  |  DB: trinetra_db",
            "HOLDINGS: Full Dossiers, Social Posts, Comments, Media Metadata",
            "PERFORMANCE: AsyncPG connection pooling, JSONB indexed schemas",
            "KEY BENEFIT: Bulletproof transactional consistency and legal evidence chain of custody."
        ]),
        ("FALKORDB GRAPH ENGINE", PURPLE_ACCENT, [
            "ROLE: Graph Cypher Property Engine & Link Analysis",
            "PORT: 6379  |  GRAPH: social_sherlock",
            "COORDINATED EDGES: Co-posting (Δt <= 15s), Shared Text (SimHash <= 3), Retweets",
            "ALGORITHMS: Louvain Community Clustering detects tightly coupled bot rings",
            "KEY BENEFIT: Distinguishes organic community discussion from coordinated brigade operations."
        ]),
        ("QDRANT VECTOR DATABASE", EMERALD_GREEN, [
            "ROLE: 384-Dim Semantic Embedding & Similarity Search",
            "PORT: 6333  |  COLLECTION: trinetra_intel",
            "MODEL: all-MiniLM-L6-v2 running 100% on-premise",
            "INDEXING: HNSW Cosine Distance Index (<15ms query time)",
            "KEY BENEFIT: Instant sub-second contextual deduplication and RAG threat dossier generation."
        ])
    ]

    card_w3 = Inches(3.64)
    card_h3 = Inches(5.2)
    start_x3 = Inches(0.8)
    gap3 = Inches(0.4)

    for i, (title, color, bullets) in enumerate(db_cards_data):
        x = start_x3 + i * (card_w3 + gap3)
        cbox = slide6.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, Inches(1.5), card_w3, card_h3)
        cbox.fill.solid()
        cbox.fill.fore_color.rgb = CARD_BG
        cbox.line.color.rgb = color
        cbox.line.width = Pt(1.5)

        ctf = cbox.text_frame
        ctf.word_wrap = True
        ctf.margin_left = ctf.margin_right = Inches(0.2)
        ctf.margin_top = Inches(0.2)

        cp0 = ctf.paragraphs[0]
        cp0.text = title
        cp0.font.size = Pt(12)
        cp0.font.bold = True
        cp0.font.color.rgb = color
        cp0.space_after = Pt(12)

        for b in bullets:
            bp = ctf.add_paragraph()
            bp.text = "• " + b
            bp.font.size = Pt(9.5)
            bp.font.color.rgb = TEXT_WHITE if "ROLE:" in b or "KEY BENEFIT:" in b or "COORDINATED EDGES:" in b else TEXT_MUTED
            if "ROLE:" in b or "KEY BENEFIT:" in b or "COORDINATED EDGES:" in b:
                bp.font.bold = True
            bp.space_after = Pt(6)

    # -------------------------------------------------------------------------
    # SLIDE 7: Proved Live Production Metrics
    # -------------------------------------------------------------------------
    slide7 = prs.slides.add_slide(blank_layout)
    set_bg(slide7)
    add_header(slide7, "Empirically Proven Production Metrics: Live Testing Proof", "EMPIRICAL RIGOR // HACKATHON JURY EVALUATION")

    metrics_cards = [
        ("< 200 ms", "Cache-Aside Query Hit Latency", "Instant dossier recall from PostgreSQL vault without re-scraping.", CYAN_ACCENT),
        ("8.2 sec", "Rapid Triage End-to-End Latency", "Ingests 18 news wires, 43 reddit discussions & computes threat score.", EMERALD_GREEN),
        ("13 Partitions", "Mode B 90-Day Temporal Slicer", "Extracted 32 validated posts & 19 news wires across 3 months.", AMBER_GOLD),
        ("1,127+ Posts", "Active Database Vault Assets", "3,623+ comments & 19 completed investigations persistently indexed.", PURPLE_ACCENT),
        ("10.44 sec", "Vite 6 Production Build Time", "Zero TypeScript/ESLint warnings, clean React 18 production bundle.", CYAN_ACCENT),
        ("100% On-Prem", "Data Sovereignty & Air-Gap", "Zero telemetry or prompt data leaks to external commercial clouds.", ROSE_ACCENT),
    ]

    mw = Inches(3.64)
    mh = Inches(2.5)
    m_xs = [Inches(0.8), Inches(4.84), Inches(8.88)]
    m_ys = [Inches(1.5), Inches(4.35)]

    for idx, (num, label, desc, col) in enumerate(metrics_cards):
        cx = m_xs[idx % 3]
        cy = m_ys[idx // 3]

        box = slide7.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, cx, cy, mw, mh)
        box.fill.solid()
        box.fill.fore_color.rgb = CARD_BG
        box.line.color.rgb = CARD_BORDER
        box.line.width = Pt(1)

        tf = box.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = Inches(0.2)
        tf.margin_top = Inches(0.2)

        p_num = tf.paragraphs[0]
        p_num.text = num
        p_num.font.size = Pt(28)
        p_num.font.bold = True
        p_num.font.color.rgb = col
        p_num.space_after = Pt(2)

        p_lbl = tf.add_paragraph()
        p_lbl.text = label.upper()
        p_lbl.font.size = Pt(11)
        p_lbl.font.bold = True
        p_lbl.font.color.rgb = TEXT_WHITE
        p_lbl.space_after = Pt(6)

        p_dsc = tf.add_paragraph()
        p_dsc.text = desc
        p_dsc.font.size = Pt(9.5)
        p_dsc.font.color.rgb = TEXT_MUTED

    # -------------------------------------------------------------------------
    # SLIDE 8: Hackathon Pitch Takeaway & Defense Against Tough Questions
    # -------------------------------------------------------------------------
    slide8 = prs.slides.add_slide(blank_layout)
    set_bg(slide8)
    add_header(slide8, "Why Social Sherlock Wins: The Judge's Evaluation Matrix", "SUMMARY & TECHNICAL DEFENSIBILITY")

    qa_items = [
        ("JUDGE QUESTION: 'Why not just use official platform APIs?'", [
            "Official APIs are paywalled ($42k/mo for X Enterprise), heavily rate-limited, and deliberately conceal coordinated bot networks.",
            "Our Mode A/B/C ingestion fleet bypasses paywalls, retrieves full comment trees, and operates at ZERO external API cost."
        ]),
        ("JUDGE QUESTION: 'How do you handle multimedia propaganda like memes or videos?'", [
            "We run a sovereign multimodal pipeline: Whisper transcribes spoken audio from reels and podcasts, while Qwen 3-VL (4B) extracts",
            "embedded meme OCR text and visual keyframe threat markers on-premise without cloud latency."
        ]),
        ("JUDGE QUESTION: 'Why use Fine-Tuned DeBERTa-v3 over generic LLMs?'", [
            "DeBERTa-v3 with disentangled attention provides deterministic, zero-hallucination token classification for 5-axis emotion vectors",
            "and toxicity scoring at 10x the throughput of generative models, with 100% on-premise air-gapped execution."
        ]),
        ("JUDGE QUESTION: 'How does the 24/7 Auto-Fetching Trend Radar work?'", [
            "APScheduler runs continuous background crawlers across news wires and social feeds. It computes rolling 24-hour Z-scores (Z >= 3.0)",
            "and streaming cosine cluster centroids to detect narrative spikes before human analysts even search for them."
        ])
    ]

    for idx, (q, answers) in enumerate(qa_items):
        cy = Inches(1.5) + idx * Inches(1.35)
        qbox = slide8.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), cy, Inches(11.73), Inches(1.22))
        qbox.fill.solid()
        qbox.fill.fore_color.rgb = CARD_BG
        qbox.line.color.rgb = CYAN_ACCENT if idx % 2 == 0 else EMERALD_GREEN
        qbox.line.width = Pt(1.2)

        qtf = qbox.text_frame
        qtf.word_wrap = True
        qtf.margin_left = Inches(0.2)
        qtf.margin_top = Inches(0.1)

        qp = qtf.paragraphs[0]
        qp.text = q
        qp.font.size = Pt(11.5)
        qp.font.bold = True
        qp.font.color.rgb = AMBER_GOLD
        qp.space_after = Pt(2)

        for a in answers:
            ap = qtf.add_paragraph()
            ap.text = "• " + a
            ap.font.size = Pt(9.5)
            ap.font.color.rgb = TEXT_WHITE
            ap.space_after = Pt(1)

    prs.save(output_path)
    print(f"Presentation successfully saved to: {output_path}")

if __name__ == "__main__":
    create_deck()
