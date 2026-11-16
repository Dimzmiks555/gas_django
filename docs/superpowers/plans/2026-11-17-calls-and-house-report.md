# Calls and House Report Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans. Do not commit without the user's instruction.

**Goal:** Record calls, show the follow-up queue and generate a house report on demand.

**Architecture:** A call holds its contact, author, outcome and optional follow-up. Only the latest call per object contributes to the queue and report. Report date calculations live in one module shared by HTML and XLSX.

**Tech Stack:** Django ORM, Bulma templates, openpyxl.

**Spec:** `docs/superpowers/specs/2026-11-17-calls-and-house-report-design.md`

## Global Constraints

Use Moscow calendar dates. One latest contract per object, most recent posted act + 1 calendar year or latest contract + 3 calendar years, and an inclusive 0–10 day window. Existing document exports remain separate. No infrastructure changes.

## Review Focus

Check cross-object contacts, duplicate submissions, queue replacement, calendar boundaries (including leap dates), multiple contracts, excluded outcomes, and matching HTML/XLSX totals.

### Task 1: Call history and queue

- [x] Write tests in `gas/test_calls_and_reports.py`: authenticated form saves the author and contact, follow-up appears in the right queue, another call removes it, and a foreign contact is rejected.
- [x] Run the new tests and confirm the endpoints are missing.
- [x] Add `ObjectCall` and `Object.gas_disconnected` in `gas/models.py`; generate the migration. Implement forms and views in `gas/calls.py`, wire the object card, menu and queue template.
- [x] Run the call tests and inspect the migration.

### Task 2: On-demand house report

- [x] Test date boundaries, latest records, status overlaps, house grouping and Excel download.
- [x] Run the tests and confirm the report is missing.
- [x] Add `house_report(today)` and `reports_page` in `gas/reports.py`, share one dataset between HTML and XLSX, and link the page in the menu.
- [x] Run the full Django test suite, migration consistency check, and `git diff --check`.
