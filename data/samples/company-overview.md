# Northstar Assist - Project Overview

Northstar Assist is a document intelligence pilot for small operations teams. The pilot began in January 2026 and is scheduled for review in July 2026.

## Objectives

The project aims to reduce manual document-review time by 40 percent while keeping every generated claim linked to inspectable evidence.

## Risks

The primary risks are inconsistent scan quality, third-party model rate limits, and accidental use of confidential documents with consumer API tiers. The mitigation plan uses OCR confidence checks, provider fallbacks, and a visible privacy notice.

## Architecture decision

SQLite is the metadata source of truth. Chroma stores retrieval vectors and can be rebuilt from extracted chunks.

