"""
Generates FINAL_ARCHITECTURE_DIAGRAM.md with exact word-for-word fidelity to the user's prompt,
with character-perfect ASCII alignment and matching Mermaid diagram.
"""

def create_diagram():
    W = 114
    top_line = '┌' + '─'*W + '┐'  # 116 chars
    bot_line = '└' + '─'*W + '┘'  # 116 chars
    sep_3col = '├' + '─'*37 + '┬' + '─'*38 + '┬' + '─'*37 + '┤'  # 116 chars
    bot_3col = '└' + '─'*37 + '┴' + '─'*38 + '┴' + '─'*37 + '┘'  # 116 chars

    def row_1col(text):
        return '│ ' + text.ljust(W - 2) + ' │'

    def row_3col(c1, c2, c3):
        return '│ ' + c1.ljust(35) + ' │ ' + c2.ljust(36) + ' │ ' + c3.ljust(35) + ' │'

    # Verify lengths
    assert len(top_line) == 116, f"top_line len: {len(top_line)}"
    assert len(bot_line) == 116, f"bot_line len: {len(bot_line)}"
    assert len(sep_3col) == 116, f"sep_3col len: {len(sep_3col)}"
    assert len(bot_3col) == 116, f"bot_3col len: {len(bot_3col)}"
    assert len(row_1col("test")) == 116, f"row_1col len: {len(row_1col('test'))}"
    assert len(row_3col("a", "b", "c")) == 116, f"row_3col len: {len(row_3col('a','b','c'))}"

    lines = []
    lines.append("# SOCIAL SHERLOCK: END-TO-END TECHNICAL ARCHITECTURE")
    lines.append("")
    lines.append("```")
    lines.append("=" * 116)
    lines.append("                          SOCIAL SHERLOCK: END-TO-END TECHNICAL ARCHITECTURE")
    lines.append("=" * 116)
    lines.append("")

    # Top boxes: 0A & 0B
    gap = 4
    # 0A and 0B: each 56 chars outer (border 54 dashes)
    l_top_0a = '┌' + '─'*54 + '┐'
    l_top_0b = '┌' + '─'*54 + '┐'
    lines.append(l_top_0a + ' '*gap + l_top_0b)
    
    r_0a_1 = '│ ' + '0A. ON-DEMAND ANALYST FRONT DOOR'.ljust(52) + ' │'
    r_0b_1 = '│ ' + '0B. 24/7 AUTONOMOUS AUTO-FETCHING TREND RADAR'.ljust(52) + ' │'
    lines.append(r_0a_1 + ' '*gap + r_0b_1)

    r_0a_2 = '│ ' + 'Analyst inputs Topic / Target Keyword Query'.ljust(52) + ' │'
    r_0b_2 = '│ ' + 'Continuous Crawlers across News RSS & Social'.ljust(52) + ' │'
    lines.append(r_0a_2 + ' '*gap + r_0b_2)

    r_0a_3 = '└' + '─'*26 + '┬' + '─'*27 + '┘'
    r_0b_3 = '│ ' + 'Rolling 24h'.ljust(52) + ' │'
    lines.append(r_0a_3 + ' '*gap + r_0b_3)

    r_0b_4 = '└' + '─'*26 + '┬' + '─'*27 + '┘'
    lines.append(' '*27 + '│' + ' '*28 + ' '*gap + r_0b_4)

    lines.append(' '*27 + '▼' + ' '*28 + ' '*gap + ' '*27 + '│ (Auto-Detected Spikes)')

    # Boxes 1A and 1B
    l_top_1a = '┌' + '─'*54 + '┐'
    l_top_1b = '┌' + '─'*54 + '┐'
    lines.append(l_top_1a + ' '*gap + l_top_1b)

    r_1a_1 = '│ ' + '1A. AGENTIC ENTITY & HANDLE RESOLUTION'.ljust(52) + ' │'
    r_1b_1 = '│ ' + '1B. HUMAN APPROVAL GATE (RESPONSIBLE AI HITL)'.ljust(52) + ' │'
    lines.append(r_1a_1 + ' '*gap + r_1b_1)

    r_1a_2 = '│ ' + '• Disambiguates Homonyms, Targets & Parodies'.ljust(52) + ' │'
    r_1b_2 = '│ ' + '• Analyst reviews & confirms target handles'.ljust(52) + ' │'
    lines.append(r_1a_2 + ' '*gap + r_1b_2)

    r_1a_3 = '│ ' + '• Discovers Target Handles & Telegram Vectors'.ljust(52) + ' │'
    r_1b_3 = '│ ' + '• Prevents collateral scraping / false leads'.ljust(52) + ' │'
    lines.append(r_1a_3 + ' '*gap + r_1b_3)

    r_1a_4 = '└' + '─'*26 + '┬' + '─'*27 + '┘'
    r_1b_4 = '└' + '─'*26 + '┬' + '─'*27 + '┘'
    lines.append(r_1a_4 + ' '*gap + r_1b_4 + ' (Analyst confirms auto-fetched spike or ad-hoc query)')

    lines.append(' '*27 + '│' + ' '*28 + ' '*gap + ' '*27 + '│ Approved Query Plan')
    lines.append(' '*27 + '└' + '─'*28 + '─'*gap + '─'*27 + '┴' + '─'*28)
    lines.append(' '*57 + '│')
    lines.append(' '*57 + '▼')

    # BOX 2: TRI-MODE INGESTION FLEET
    lines.append(top_line)
    lines.append(row_1col('2. TRI-MODE INGESTION FLEET ( Multi-Platform Stealth Swarm)'))
    lines.append(sep_3col)
    lines.append(row_3col('MODE A: RAPID INTEL ENGINE', 'MODE B: N-DAY TEMPORAL SLICER', 'MODE C: OSAM STEALTH FLEET'))
    lines.append(row_3col('• Fast Google News RSS & Reddit', '• Time based Micro-Partitions', '• Headless Anti-Fingerprint Swarm'))
    lines.append(row_3col('', '• Date-Bounded Queries (after/bef)', ''))
    lines.append(row_3col('• Real-Time Threat Signal Spike', '', '• Full Nested Comments & Media Stream'))
    lines.append(bot_3col)

    lines.append(' '*57 + '│ Unified Raw Candidate Streams (Text, Audio, Video & Images)')
    lines.append(' '*57 + '▼')

    # BOX 3: C2 API GATEWAY
    lines.append(top_line)
    lines.append(row_1col('3. COMMAND & CONTROL API GATEWAY & PIPELINE CONTROLLER'))
    lines.append(row_1col('FastAPI ASGI Core'))
    lines.append(bot_line)

    lines.append(' '*57 + '│ Clean Disambiguated Candidates & Harvested Media Streams')
    lines.append(' '*57 + '▼')

    # BOX 4: COGNITIVE FORENSICS, DeBERTa-v3 NLP & MULTIMODAL ENGINES
    lines.append(top_line)
    lines.append(row_1col('4. COGNITIVE FORENSICS, DeBERTa-v3 NLP & MULTIMODAL ENGINES'))
    lines.append(sep_3col)
    lines.append(row_3col('ASTROTURF BOTNET DETECTOR', 'FINE-TUNED DeBERTa-v3 NLP ENGINE', 'MULTIMODAL VLM & TEMPORAL ENGINE'))
    lines.append(row_3col('', '• Contextual Stance & Emotion Vector', '• Audio STT: Whisper Speech-to-Text'))
    lines.append(row_3col('• Bot Discount: Wi <= 0.15', '  E = [Supp, Agst, Exct, Anx, Sarc]', '  transcribes podcast & video audio'))
    lines.append(row_3col('• Hybrid Near-Duplicate:', '• Fine-Tuned Sentiment & Toxicity', '• Vision VLM: Qwen 3-VL (4B) for'))
    lines.append(row_3col('  SimHas + Qdrant 384-Dim Cosine', '  Classification', '  meme OCR & video frame forensics'))
    lines.append(row_3col('', '• Emoji Dissonance Sarcasm Invert', '• Temporal Velocity and Viral Half-Life'))
    lines.append(row_3col('• MD5 Exact Hash Pre-Filter', '', ''))
    lines.append(bot_3col)

    lines.append(' '*57 + '│ Structured Analytics & Coordinated Graph Edges')
    lines.append(' '*57 + '▼')

    # BOX 5: SOVEREIGN TRI-DATABASE VAULT
    lines.append(top_line)
    lines.append(row_1col('5. SOVEREIGN TRI-DATABASE VAULT (100% On-Premise Air-Gapped // Zero Cloud Leakage)'))
    lines.append(sep_3col)
    lines.append(row_3col('POSTGRESQL 16 ENTERPRISE', 'FALKORDB GRAPH ENGINE (:6379)', 'QDRANT VECTOR DATABASE (:6333)'))
    lines.append(row_3col('• Relational ACID Master Vault', '• Louvain Community Clustering on', '• 384-Dim all-MiniLM-L6-v2 Vectors'))
    lines.append(row_3col('• Full Dossiers, Posts, Comments', '  Coordinated Edges:', '• HNSW Cosine Distance Index'))
    lines.append(row_3col('• Cryptographic Evidence Trail', '  (Co-posting , Shared text', '• Contextual Semantic Deduplication'))
    lines.append(row_3col('• JSONB Indexed Temporal Curves', '   SimHash, Co-Retweets)', '• Air-Gapped RAG Dossier Retrieval'))
    lines.append(bot_3col)

    lines.append(' '*57 + '│ Real-Time Streaming Telemetry')
    lines.append(' '*57 + '▼')

    # BOX 6: EXECUTIVE COMMAND HUD
    lines.append(top_line)
    lines.append(row_1col('6. EXECUTIVE COMMAND HUD'))
    lines.append(row_1col('Interactive Cytoscape Network Graph  •  Live Z-Score Radar  •  PDF Dossier Generator'))
    lines.append(bot_line)

    lines.append(' '*57 + '│')
    lines.append(' '*57 + '▼')

    # BOX 7: OPERATIONAL DELIVERABLES // WHAT THE ANALYST GETS
    lines.append('=' * 116)
    lines.append(' 7. OPERATIONAL DELIVERABLES // WHAT THE ANALYST GETS:')
    lines.append(' • Flagged Inauthentic Accounts   : Accounts mathematically discounted (W_i <= 0.15) & identified as bot brigade.')
    lines.append(' • Emotion AND STANCE Curves      : Chronological evolution of Supportive, Against, Excitement, Anxiety & Sarcasm.')
    lines.append(' • Coordinated Botnet Ring Graph  : FalkorDB cluster visualization proving coordinated inauthentic timing & text.')
    lines.append(' • Multimodal Threat Intelligence : Whisper spoken dialogue transcripts + Qwen 3-VL (4B) meme OCR & frame forensics.')
    lines.append(' • Verified Evidence Dossier      : Instant intelligence dossier with cryptographic verification & chain of custody.')
    lines.append('=' * 116)
    lines.append('```')
    lines.append('')

    # Mermaid diagram matching the exact words
    lines.append('## 2. Mermaid Flowchart Diagram')
    lines.append('')
    lines.append('```mermaid')
    lines.append('flowchart TD')
    lines.append('    classDef box fill:#131a2a,stroke:#38bdf8,stroke-width:2px,color:#f8fafc;')
    lines.append('    classDef hitl fill:#131a2a,stroke:#34d399,stroke-width:2px,color:#f8fafc;')
    lines.append('    classDef cog fill:#131a2a,stroke:#fbbf24,stroke-width:2px,color:#f8fafc;')
    lines.append('    classDef db fill:#131a2a,stroke:#a855f7,stroke-width:2px,color:#f8fafc;')
    lines.append('    classDef out fill:#0f172a,stroke:#f43f5e,stroke-width:2px,color:#f8fafc;')
    lines.append('')
    lines.append('    subgraph S0["FRONT DOOR & RESPONSIBLE AI"]')
    lines.append('        D0A["0A. ON-DEMAND ANALYST FRONT DOOR<br/>Analyst inputs Topic / Target Keyword Query"]:::box')
    lines.append('        D0B["0B. 24/7 AUTONOMOUS AUTO-FETCHING TREND RADAR<br/>Continuous Crawlers across News RSS & Social<br/>Rolling 24h"]:::box')
    lines.append('        D1A["1A. AGENTIC ENTITY & HANDLE RESOLUTION<br/>• Disambiguates Homonyms, Targets & Parodies<br/>• Discovers Target Handles & Telegram Vectors"]:::box')
    lines.append('        D1B["1B. HUMAN APPROVAL GATE (RESPONSIBLE AI HITL)<br/>• Analyst reviews & confirms target handles<br/>• Prevents collateral scraping / false leads"]:::hitl')
    lines.append('        D0A --> D1A --> D1B')
    lines.append('        D0B -->|"Auto-Detected Spikes"| D1B')
    lines.append('    end')
    lines.append('')
    lines.append('    subgraph S1["2. TRI-MODE INGESTION FLEET ( Multi-Platform Stealth Swarm)"]')
    lines.append('        direction LR')
    lines.append('        M_A["MODE A: RAPID INTEL ENGINE<br/>• Fast Google News RSS & Reddit<br/>• Real-Time Threat Signal Spike"]:::box')
    lines.append('        M_B["MODE B: N-DAY TEMPORAL SLICER<br/>• Time based Micro-Partitions<br/>• Date-Bounded Queries (after/bef)"]:::box')
    lines.append('        M_C["MODE C: OSAM STEALTH FLEET<br/>• Headless Anti-Fingerprint Swarm<br/>• Full Nested Comments & Media Stream"]:::box')
    lines.append('    end')
    lines.append('')
    lines.append('    subgraph S2["3. COMMAND & CONTROL API GATEWAY & PIPELINE CONTROLLER"]')
    lines.append('        GW["FastAPI ASGI Core"]:::box')
    lines.append('    end')
    lines.append('')
    lines.append('    subgraph S3["4. COGNITIVE FORENSICS, DeBERTa-v3 NLP & MULTIMODAL ENGINES"]')
    lines.append('        direction LR')
    lines.append('        C1["ASTROTURF BOTNET DETECTOR<br/>• Bot Discount: Wi &le; 0.15<br/>• Hybrid Near-Duplicate: SimHas + Qdrant 384-Dim Cosine<br/>• MD5 Exact Hash Pre-Filter"]:::cog')
    lines.append('        C2["FINE-TUNED DeBERTa-v3 NLP ENGINE<br/>• Contextual Stance & Emotion Vector E = [Supp, Agst, Exct, Anx, Sarc]<br/>• Fine-Tuned Sentiment & Toxicity Classification<br/>• Emoji Dissonance Sarcasm Invert"]:::cog')
    lines.append('        C3["MULTIMODAL VLM & TEMPORAL ENGINE<br/>• Audio STT: Whisper Speech-to-Text transcribes podcast & video audio<br/>• Vision VLM: Qwen 3-VL (4B) for meme OCR & video frame forensics<br/>• Temporal Velocity and Viral Half-Life"]:::cog')
    lines.append('    end')
    lines.append('')
    lines.append('    subgraph S4["5. SOVEREIGN TRI-DATABASE VAULT (100% On-Premise Air-Gapped // Zero Cloud Leakage)"]')
    lines.append('        direction LR')
    lines.append('        DB1["POSTGRESQL 16 ENTERPRISE<br/>• Relational ACID Master Vault<br/>• Full Dossiers, Posts, Comments<br/>• Cryptographic Evidence Trail<br/>• JSONB Indexed Temporal Curves"]:::db')
    lines.append('        DB2["FALKORDB GRAPH ENGINE (:6379)<br/>• Louvain Community Clustering on Coordinated Edges:<br/>(Co-posting , Shared text SimHash, Co-Retweets)"]:::db')
    lines.append('        DB3["QDRANT VECTOR DATABASE (:6333)<br/>• 384-Dim all-MiniLM-L6-v2 Vectors<br/>• HNSW Cosine Distance Index<br/>• Contextual Semantic Deduplication<br/>• Air-Gapped RAG Dossier Retrieval"]:::db')
    lines.append('    end')
    lines.append('')
    lines.append('    subgraph S5["6. EXECUTIVE COMMAND HUD"]')
    lines.append('        HUD["Interactive Cytoscape Network Graph • Live Z-Score Radar • PDF Dossier Generator"]:::box')
    lines.append('    end')
    lines.append('')
    lines.append('    subgraph S6["7. OPERATIONAL DELIVERABLES // WHAT THE ANALYST GETS"]')
    lines.append('        DEL["• Flagged Inauthentic Accounts : Accounts mathematically discounted (W_i &le; 0.15) & identified as bot brigade.<br/>• Emotion AND STANCE Curves : Chronological evolution of Supportive, Against, Excitement, Anxiety & Sarcasm.<br/>• Coordinated Botnet Ring Graph : FalkorDB cluster visualization proving coordinated inauthentic timing & text.<br/>• Multimodal Threat Intelligence : Whisper spoken dialogue transcripts + Qwen 3-VL (4B) meme OCR & frame forensics.<br/>• Verified Evidence Dossier : Instant intelligence dossier with cryptographic verification & chain of custody."]:::out')
    lines.append('    end')
    lines.append('')
    lines.append('    D1B -->|"Approved Query Plan"| M_A & M_B & M_C')
    lines.append('    M_A & M_B & M_C -->|"Unified Raw Candidate Streams (Text, Audio, Video & Images)"| GW')
    lines.append('    GW -->|"Clean Disambiguated Candidates & Harvested Media Streams"| C1 & C2 & C3')
    lines.append('    C1 & C2 & C3 -->|"Structured Analytics & Coordinated Graph Edges"| DB1 & DB2 & DB3')
    lines.append('    DB1 & DB2 & DB3 -->|"Real-Time Streaming Telemetry"| HUD')
    lines.append('    HUD --> DEL')
    lines.append('```')

    content = '\n'.join(lines)
    with open("E:\\social_sherlock\\FINAL_ARCHITECTURE_DIAGRAM.md", "w", encoding="utf-8") as f:
        f.write(content)
    print("FINAL_ARCHITECTURE_DIAGRAM.md created successfully!")

if __name__ == "__main__":
    create_diagram()
