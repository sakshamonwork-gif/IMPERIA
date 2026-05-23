<claude-mem-context>
# Memory Context

# [IMPERIA-clean] recent context, 2026-05-23 11:25am GMT+2

Legend: 🎯session 🔴bugfix 🟣feature 🔄refactor ✅change 🔵discovery ⚖️decision
Format: ID TIME TYPE TITLE
Fetch details: get_observations([IDs]) | Search: mem-search skill

Stats: 44 obs (18,119t read) | 157,722t work | 89% savings

### May 22, 2026
314 7:46p 🔵 IMPERIA Project Structure Mapped
315 " 🔵 IMPERIA Has Existing Uncommitted Changes Across Core Files
316 7:48p 🔵 Research Synthesizer Agent Uses Generic Hardcoded Template Output
317 " 🔵 IMPERIA Phase 9 Agent Architecture -- Full Schema and Spec Registry Mapped
318 " 🔵 News Event Agent Uses Keyword-Only Materiality Filter With No Ticker Relevance Check
319 " 🔵 Macro Agent Falls Back to "Data Unavailable" With No ETF Proxy Logic
320 7:49p 🔵 Evidence Packet Builders Map All Agent Data Scopes -- Shared Bundle With No Per-Agent Filtering
321 " 🔵 QueryRouter Is Fully Deterministic Keyword-Based -- Missing Geopolitical/Macro/Comparison Intents
322 " 🔵 FastAnswerService Has Good Formatting Helpers But Scenarios Use Wrong Field Names
323 " 🔵 ChatService Ticker Extraction Has Stop-Word List Gap -- "WAR" and Question Words Could Match Tickers
324 7:50p 🔵 News Provider Only Uses yfinance -- Marketaux, FMP News, Tavily Not Implemented
325 " ⚖️ IMPERIA Deep Search Quality Overhaul -- 8-Step Implementation Plan Finalized
326 " 🔴 LLM Client Fixed -- JSON Extraction Tolerates Fenced Output, DeepSeek V4 Token/Reasoning Support Added
327 " 🟣 LLM Client Tests Added -- Covers JSON Extraction, Token Omission, and DeepSeek V4 Reasoning Fields
328 7:51p 🔴 Deep Search LLM Refinement Switched From synthesis_only to all_except_auditor -- Token Limits De-hardcoded
329 " 🔴 Backend Research Schema Cleaned Up -- Removed Duplicate/Aliased Fields From Scenario, AgentOutput, MovementDriver
330 " 🟣 Agent LLM Reasoning Tests Updated -- New Tests for Default Mode and Token Limit Env Vars
331 7:52p ✅ Config Updated -- DeepSeek Default Model Changed to deepseek-v4-pro, Marketaux and FMP Alias Added
332 7:53p 🟣 News Provider Upgraded -- Marketaux and FMP News Added as Priority Sources Above yfinance
333 " 🔵 Stale References to deepseek-chat Default Remain in Test Files and .env.example
334 " 🔵 test_config_helpers.py Has Two Failing Assertions After DeepSeek Default Model Change
335 " 🔴 Config Helper Tests Fixed -- Updated Default Model Assertions and Added Alias/Marketaux Coverage
336 7:54p 🔴 Chart Endpoint Fixed -- Now Returns Top-Level points Array Alongside chart.data.rows
337 " 🟣 All 78 Backend Tests Pass After LLM Client, Agent Runtime, and Config Changes
338 " 🔵 Frontend types.ts Has Stale Scenario and AgentOutput Field Names That Don't Match Backend Schema
339 7:55p 🔵 Frontend StockChart Already Expects Top-Level points -- Chart Fix Is Complete End-to-End
340 " 🔴 DataQuality Schema Fixed -- citation_coverage and fabrication_risk Now Optional With None Default
341 " 🔴 Frontend types.ts Schema Aligned to Backend -- Scenario, AgentOutput, DataQuality, DeepResearchResponse Updated
342 " 🔴 ScenarioCards Component Fixed -- Now Renders summary/drivers With Legacy Fallback to thesis/key_factors
343 7:56p 🔴 DataQualityNotes Component Fixed -- Handles Null citation_coverage, Merges All Warning Sources
344 " 🔴 AgentCard Citation Chips Fixed -- Now Uses output.citations Instead of Removed citation_ids
345 " 🔴 Stock Service Chart Endpoint Hardened -- Points Extraction Extracted to Helper, 3mo Window Added
346 " 🔵 stock_service.py Has Syntax Error -- _chart_points Helper Placed Inside Class Breaking get_news except Block
347 " 🔵 Test Suite: 100 Pass, 1 Fail -- DataQuality test_lists_default_empty Fails on fabrication_risk
348 7:57p 🔴 stock_service.py Syntax Error Fixed -- _chart_points Helper Moved to Module Level After Class
349 " 🔵 stock_service.py Still Has Structural Error -- _chart_points Placed Between get_news and get_fundamentals Methods
350 " 🔴 stock_service.py Structural Error Fixed -- Misplaced _chart_points Removed From Between Class Methods
351 " 🔴 _chart_points Helper Finally Placed at True Module Level After get_filings
352 7:58p 🔵 stock_service.py Syntax Verified Clean -- DataQuality Schema Also Correct But Test Still Failing
353 " 🟣 Chart Contract Tests Added -- Verifies top-level points With Case-Insensitive Row Mapping
354 7:59p 🟣 All 108 Backend Tests Pass -- Schema, Chart, LLM, and Agent Runtime Changes Verified
355 " 🔵 AgentCard.tsx Has Double Fallback -- output.citation_ids Still Referenced as Primary With output.citations as Secondary
356 " 🟣 News Relevance Scoring Engine Implemented -- Ticker-Specific Filtering With Multi-Signal Scoring
357 8:00p 🟣 News Relevance Tests Added and ETF Detection Fixed for Title-Leading ETF Pattern

Access 158k tokens of past work via get_observations([IDs]) or mem-search skill.
</claude-mem-context>