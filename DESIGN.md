# InvoiceAI design: "Harbour" (layout rules from "Quiet Ledger")

For accountants and small shop owners in India clearing 100 to 500 bills a month. The goal is to
clear flagged invoices fast and export to Excel. A quiet, dense bookkeeping tool, not an AI demo.

## What was wrong with the earlier looks (why they were replaced)
(Written for the first redesign.) Gradient banner with a stock 3-step strip; four metric cards; pill tabs; glow and hover lifts on
cards; a decorative palette (violet, then green and gold) chosen for mood, not for the job;
rubber-stamp status marks; icons in empty states; "demo" styling on everything. All of it competed
with the one thing users do: look at an invoice and fix a number.

## Colour: "Harbour" (each has one job)
The first version used a dark green on warm grey. It was replaced because it looked flat and too
close to every other finance tool. Harbour keeps the quiet, dense layout and changes the colour and
adds a little motion.

| Token | Value | Role |
|---|---|---|
| work area | #FFFFFF | all working surfaces |
| mist | #EDF3F5 | inputs, the area behind the document, table headers |
| tint | #E3F0F3 | hover on rows, drop zone on hover |
| text | #14232A | body |
| secondary | #52646B | labels, captions (5.5:1 on mist) |
| action (petrol) | #0C5B6D | buttons, active tab, focus, links (7.7:1 on white) |
| checked | #1B7A4B | "Checked" status (5.3:1 on white) |
| amber | #9A5B00 | warnings and flag reasons only (5.0:1 on its cream notice) |
| red | #A4322B | unreadable file |
| rule | #D3E0E4 | every border, 1px |
| sidebar ink | #0B3A45 | sidebar background; text #E8F3F5 (10.9:1), buttons #11505F, accent #7CD3E0 |

Contrast figures were measured with the contrast checker, not guessed.

## Motion
Short and used once, only where something changed:
- tab content rises 6px and fades in (0.26 s) when you switch tabs
- dialogs (welcome, sign-in) scale in from 97% (0.2 s)
- flag reasons, notices and empty states drop in 4px (0.22 s)
- the finished batch list fades in row by row (40 ms apart); the live list does not animate, because
  it redraws several times a second and would flicker
- buttons ease their colour and press down slightly; rows and the drop zone get a tint on hover
- nothing loops, pulses or glows
- `prefers-reduced-motion` turns all of it off

## Type
IBM Plex Sans for text (14px base, headings 22/18/16). IBM Plex Mono with tabular numerals for
amounts and dates, right-aligned, 2 decimals, Indian grouping (12,34,567.50).

## Shape
6px corners, thin borders, no shadows, no gradients, no emoji, no icons for decoration.

## Rules
Amber means "check this" and nothing else. Keep the three colour jobs apart: petrol acts, green confirms, amber warns. No metric cards, hero headings, chat boxes or cards
around every section. Custom CSS stays small; theme tokens live in `.streamlit/config.toml`.

## Screens
1. **Upload**: one drop zone. While a batch runs, a file list shows each file's status (Waiting,
   Reading, Extracting, Checked, Needs review, Unreadable) with a one-line reason and seconds taken.
   The last batch stays listed below. Empty state says what to do first.
2. **Review**: queue of flagged files on top; the page on warm grey on the left with thin amber boxes
   (no labels on the page, they covered numbers); fields on the right, the reason in amber under each
   field; line items in an editable table; Skip and Approve and next.
3. **Export**: columns on the left, 5-row preview and downloads on the right. Amounts right-aligned in
   Plex Mono style with Indian grouping. Original file name is always the first column.
4. **Create invoice**: form left, live PDF preview right. The PDF reuses the same green and grey.

## Sign-in and the welcome popup
Sign-in is optional and kept out of the way. A popup on the first visit states the demo-only notice
and offers "Continue as guest" or "Sign in". Afterwards sign-in lives at the bottom of the sidebar and
opens in a small dialog. Only reading your own files needs it, because that spends the Gemini quota.

## Not used, on purpose
Spend-by-vendor chart and metric cards (not part of the job), celebration toasts, icons on buttons
that only decorate, status colours other than green, amber and red.
