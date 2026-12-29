"""Allow score-based text labels without rewriting existing reports."""
from alembic import op

revision = "93ab804efc12"
down_revision = "28c701c528f1"
branch_labels = None
depends_on = None

OLD = "classification IN ('likely_authentic','likely_ai_generated','potentially_manipulated','inconclusive','analysis_failed')"
NEW = OLD + " OR (modality = 'text' AND classification IN ('ai_generated','human_written'))"


def upgrade():
    op.drop_constraint("valid_classification", "analysis_records", type_="check")
    op.create_check_constraint("valid_classification", "analysis_records", NEW)


def downgrade():
    # Restore legacy text labels in both the summary and the saved report.
    op.execute("""
        UPDATE analysis_records SET classification = 'inconclusive',
            metadata = jsonb_set(metadata, '{classification}', '"inconclusive"'::jsonb)
        WHERE modality = 'text' AND classification IN ('ai_generated','human_written')
    """)
    op.drop_constraint("valid_classification", "analysis_records", type_="check")
    op.create_check_constraint("valid_classification", "analysis_records", OLD)
