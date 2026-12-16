from alembic import op

revision = "025_plus_payback_years"
down_revision = "024_plus_row_level_security"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        UPDATE proposals
           SET kpi_payback = round(((calculation_result->'detail'->>'pbp')::numeric / 12), 2),
               calculation_result = jsonb_set(
                   jsonb_set(calculation_result, '{kpis,payback_period_years}',
                             to_jsonb(round(((calculation_result->'detail'->>'pbp')::numeric / 12), 2))),
                   '{kpis,payback_months}', calculation_result->'detail'->'pbp')
         WHERE calculation_result->>'source' = 'wizard'
           AND jsonb_typeof(calculation_result->'detail'->'pbp') = 'number'
    """)


def downgrade() -> None:
    op.execute("""
        UPDATE proposals
           SET kpi_payback = (calculation_result->'detail'->>'pbp')::numeric
         WHERE calculation_result->>'source' = 'wizard'
           AND jsonb_typeof(calculation_result->'detail'->'pbp') = 'number'
    """)
