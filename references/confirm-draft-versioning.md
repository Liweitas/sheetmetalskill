# Confirm-draft versioning (factory vN vs revN)

**Source:** user t69u, 2026-10-28 (Asia/Shanghai); **superseding bump policy** user t43u/t44u, 2026-10-28 (v2.8.11).
**Hard rule pointers:** SKILL.md user hard rule 11 (partially superseded) + **rule 14** (new default).

Outbound trust: only the live `{VER}_CONFIRM_DRAFT.zip` + matching `{VER}_CONFIRM_DRAFT.zip.sha256` is authoritative. Never treat older chat attachments, `_before_*` archives, or `*_CONFIRM_DRAFT_revN.zip` as the current outbound package.


## Outbound zip filename + order-number outer directory (user-confirmed 2026-11-26)

Hard rule pointer: SKILL.md user hard rule 13.

**Single canonical workspace location (user-confirmed 2026-11-26):** final drawing artifacts live only under `/Users/liweitas001/Desktop/aiqing/work/drawing/客户图纸/YYYYMMDD/<ORDER_ID>/<VER>/`. The live ZIP and `.sha256` are siblings of `<VER>/` under the order directory. `订单待确认/<ORDER_ID>/<VER>/` is for in-progress work only. Do not publish final output from or duplicate it under `WORK_vN`, `run_vN`, Downloads, or another workspace root. `YYYYMMDD` is the order/version date code. Unordered projects use `客户图纸/YYYYMMDD/无订单/<PROJECT_NAME>/<VER>/`, with `kind=project`; the project name is not an invented order number. See [fixed local archive](local-drawing-archive.md). On a version bump, keep only the new version as current and move old package materials to that order's `SUPERSEDED/`.

- Outbound zip **filenames must start with the factory code VER**:
  `{VER}_CONFIRM_DRAFT.zip`, `{VER}_CONFIRM_DRAFT_revN.zip`, `{VER}_OPEN_ME.zip`.
- **Forbidden** as outbound live / chat attachments: bare `CONFIRM_DRAFT.zip`,
  `CONFIRM_DRAFT_revN.zip`, `CONFIRM_DRAFT_current.zip` (download name collisions;
  macOS Archive Utility creates a folder named after the zip when there are multiple
  top-level entries, which then collides across orders).
- For an order, the ZIP has exactly one top-level directory named with the **real customer order number**, then the drawing version directory: `<ORDER_ID>/<VER>/...`.
  Keep CHANGELOG inside `<ORDER_ID>/<VER>/DOC/{VER}_CHANGELOG.txt`. No loose top-level files beside the order directory.
- The dated archive path is `客户图纸/YYYYMMDD/<ORDER_ID>/`. Store the live `{VER}_CONFIRM_DRAFT.zip` directly in this order folder, alongside the extracted/current `<VER>/` directory; do not put the ZIP inside `<VER>/`.
- After extraction, the ZIP itself creates `<ORDER_ID>/<VER>/...`, with the PDF under `<ORDER_ID>/<VER>/PDF/` and the other deliverables under their corresponding folders. Example: `客户图纸/20261118/3316998865128012695/{VER}_CONFIRM_DRAFT.zip` extracts to `3316998865128012695/<VER>/PDF/...`.
- Never substitute VER, date, sequence, price, or a local task folder for the real order number. If no order number exists, use the explicit unordered-project namespace in [fixed local archive](local-drawing-archive.md); the ZIP prefix is `<PROJECT_NAME>/<VER>/`. Do not invent an order ID or scatter final packages in work folders.
- Chat attachments must point at the VER-prefixed paths so the downloaded
  filename on disk also carries VER.

The final reply must include the existing live ZIP’s **full absolute path**; a download link alone is insufficient. Use `scripts/archive_delivery.py` after the engineering gates to preserve bytes and publish to the fixed directory.

## When to bump factory vN (NEW DEFAULT — user t43u/t44u / v2.8.11)

**Each new confirmation package the user will download/unzip must bump the factory trailing `vN`** (v1→v2→v3…). This **supersedes** the older t69u sentence that said PDF layout / README / packaging-only tweaks do **not** bump factory v.

Bump factory `vN` for **any** new outbound `CONFIRM_DRAFT` the user is meant to download — including:

- PDF style / layout changes
- packaging / zip naming / README changes
- **and** geometry / hole / structure changes

Do **not** keep shipping the same `…-v1` folder for successive confirm drafts just because geometry is unchanged. After unzip, the folder and every file prefix must show the new trailing `vN`.

Full rename requirements on bump:

- Zip filename = `{NEW_VER}_CONFIRM_DRAFT.zip` (optional same-payload `{NEW_VER}_OPEN_ME.zip`)
- Zip has exactly one top-level dir = `<ORDER_ID>/`, then `<NEW_VER>/`
- Every drawing file inside is prefixed with `{NEW_VER}` (PDF pages, STEP headers, DXF names, DOC, NEST, etc.)
- Old factory VER’s complete live zip(+sha256) moves into `SUPERSEDED/`
- Write a CHANGELOG line explaining the bump reason
- Keep `production_release=false` unless the user said otherwise

Still keep:

- First five segments `S-材质-板厚-日期-编号` unchanged when only revising the same order; only bump trailing `-vN`
- Geometry-hash-preserving rename when geometry is unchanged (`scripts/release_package.py rename`; re-render PDFs so every page prints `NEW_VER`)

## revN (optional internal snapshot — not the preferred user-facing path)

`revN` under the *current* factory VER is fine as an **internal** snapshot (same live `{VER}_CONFIRM_DRAFT.zip`, plus `{VER}_CONFIRM_DRAFT_revN.zip` + CHANGELOG line). Helper:

```bash
python3 scripts/snapshot_confirm_rev.py /ABS/named_release_or_order_dir "short what changed"
```

That script finds the live `{VER}_CONFIRM_DRAFT.zip`, picks next revN, copies zip + writes sha256, appends the CHANGELOG line, prints paths/sha256. It does **not** bump factory v — and **must not** be treated as the preferred outbound distinction for the user. Prefer bumping factory `vN` for any new package the user will download/unzip; do not rely on bare `CONFIRM_DRAFT_revN` under an old `…-v1` name as the user-facing unzip folder.

When you *do* take an internal same-v revN snapshot:

1. Keep the live file named `{VER}_CONFIRM_DRAFT.zip` (always = current). Rebuild or overwrite that live zip as usual; refresh `{VER}_CONFIRM_DRAFT.zip.sha256`.
2. **Also** copy the current live zip to `{VER}_CONFIRM_DRAFT_revN.zip` and write matching `{VER}_CONFIRM_DRAFT_revN.zip.sha256` (same sidecar style: `hex  basename`).
3. `N` = next integer among existing `*_CONFIRM_DRAFT_rev*.zip` in that folder; start at `0` if none.
4. Append **one** line to `{VER}_CHANGELOG.txt` (create if missing):

```text
YYYY-MM-DD HH:MM Asia/Shanghai | revN | short what changed | sha256=<hex>
```

## Stop ad-hoc backup names

Once revN + CHANGELOG exist for a VER (or after a factory-v bump with SUPERSEDED), stop inventing new ad-hoc names such as `_CONFIRM_DRAFT_before_t67u_pdf_home` for future backups. Existing `before_*` archives may be **copied** (or renamed) into `revN` / `SUPERSEDED` for backfill; do not delete them without a verified copy. Prefer moving verified ad-hoc backups into `SUPERSEDED/` under the order to reduce clutter (keep their `.sha256` with them).

## SUPERSEDED on factory bump

When factory v does bump:

1. Publish the new `…-v(N+1)` named_release / stage as usual (full prefix rename + PDF re-render).
2. Move the previous factory-v complete confirm ZIP + `.sha256` (and OPEN_ME if present) into `SUPERSEDED/` (order-root or named_release-local pattern already in use).
3. Do not delete the superseded package without a verified copy in `SUPERSEDED/`.

## Checklist (new outbound confirm draft)

- [ ] Decide next factory `NEW_VER` (same first five segments, bump trailing vN).
- [ ] Geometry unchanged → `release_package.py rename` (geom hashes equal) + re-render PDFs with NEW_VER; geometry changed → rebuild then package under NEW_VER.
- [ ] Live `{NEW_VER}_CONFIRM_DRAFT.zip` (+ optional OPEN_ME) written; sha256 refreshed.
- [ ] Zip has exactly one top-level order-number directory, containing exactly the current NEW_VER directory; drawing files prefixed NEW_VER; CHANGELOG inside that tree with bump reason.
- [ ] Old factory VER live zip(+sha256) moved to `SUPERSEDED/`.
- [ ] Outbound message attaches only live NEW_VER zip + its sha256 (no bare CONFIRM_DRAFT*.zip).
- [ ] `production_release=false` unless user authorized otherwise.
- [ ] Prefer factory-v bump over shipping another revN under the old v folder for user download.
