"""Allow score-based image labels without rewriting existing reports."""
from alembic import op

revision = "41c8f2b9d360"
down_revision = "93ab804efc12"
branch_labels = None
depends_on = None

OLD = "classification IN ('likely_authentic','likely_ai_generated','potentially_manipulated','inconclusive','analysis_failed')"
OLD = OLD + " OR (modality = 'text' AND classification IN ('ai_generated','human_written'))"


NEW = OLD + " OR (modality = 'image' AND classification IN ('synthetic','authentic'))"


def upgrade():
    op.drop_constraint("valid_classification", "analysis_records", type_="check")
    op.create_check_constraint("valid_classification", "analysis_records", NEW)


def downgrade():
    # Restore legacy image labels in both the summary and the saved report.
    op.execute("""
        UPDATE analysis_records SET classification = 'inconclusive',
            metadata = jsonb_set(metadata, '{classification}', '"inconclusive"'::jsonb)
        WHERE modality = 'image' AND classification IN ('synthetic','authentic')
    """)
    op.drop_constraint("valid_classification", "analysis_records", type_="check")
    op.create_check_constraint("valid_classification", "analysis_records", OLD)
