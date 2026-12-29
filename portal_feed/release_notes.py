"""Release notes for feed items. Notes live on Product Info records linked to each Build.

Callers must pass only Build IDs that are already in the requesting uid's feed.
Never look up notes for Private content the uid is not entitled to.
"""

NOTES_FIELD = "release_latest_notes_c"
LINK = "scans_build_pinfo_product_information"


def notes_for_builds(client, build_ids):
    """Return {build_id: [notes, ...]} with blank notes dropped."""
    out = {}
    for build_id in build_ids:
        records = client.related("Builds", build_id, LINK, fields=["name", NOTES_FIELD])
        notes = [r.get(NOTES_FIELD).strip() for r in records if (r.get(NOTES_FIELD) or "").strip()]
        out[build_id] = notes
    return out
