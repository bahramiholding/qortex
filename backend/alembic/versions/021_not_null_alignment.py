from alembic import op

revision = "021_not_null_alignment"
down_revision = "020_revoke_cross_org_shares"
branch_labels = None
depends_on = None

COLUMNS: dict[str, tuple[str, ...]] = {
    "sms_provider_configs_v2": ('created_at', 'is_active', 'test_mode', 'updated_at'),
    "alerts": ('created_at', 'is_read', 'severity'),
    "api_access_grants": ('created_at', 'updated_at'),
    "api_keys": ('created_at', 'is_active', 'scopes'),
    "audit_logs": ('severity', 'success'),
    "backup_jobs": ('destination', 'started_at', 'status', 'triggered_by'),
    "department_ticket_configs": ('updated_at',),
    "discount_codes": ('applicable_plan_ids', 'created_at', 'discount_type', 'is_active', 'used_count'),
    "documents": ('category', 'created_at', 'file_size_bytes', 'is_deleted', 'org_id', 'storage_backend', 'uploaded_by', 'virus_scanned'),
    "license_plans": ('created_at', 'features', 'is_active', 'max_users', 'updated_at'),
    "licenses": ('created_at', 'free_proposal_bonus', 'is_free', 'max_proposals', 'max_users', 'notified_expiry_30d', 'price_paid_rial', 'proposals_used', 'source', 'starts_at', 'status', 'updated_at'),
    "org_departments": ('created_at',),
    "org_hierarchy_links": ('created_at', 'status'),
    "org_ticket_settings": ('allow_member_to_member', 'auto_assign_to_org_admin', 'require_category', 'updated_at'),
    "org_trash_settings": ('purge_requires_super_admin_approval', 'retention_days', 'updated_at'),
    "org_validation_overrides": ('updated_at',),
    "organization_memberships": ('can_ticket_org', 'can_ticket_peers', 'created_at', 'joined_at', 'org_role', 'status', 'updated_at'),
    "organizations": ('created_at', 'is_active', 'license_type', 'updated_at'),
    "payment_gateway_configs": ('created_at', 'is_active', 'test_mode', 'updated_at'),
    "payment_transactions": ('created_at', 'status'),
    "phone_otps": ('attempts', 'consumed', 'created_at', 'max_attempts', 'verified'),
    "plan_categories": ('created_at', 'is_active'),
    "proposal_comments": ('created_at', 'is_resolved', 'proposal_id', 'user_id'),
    "proposal_force_submits": ('created_at',),
    "proposal_observers": ('created_at', 'status'),
    "proposal_shares": ('can_download', 'created_at'),
    "proposal_versions": ('changed_by', 'created_at', 'proposal_id'),
    "proposals": ('admin_overhead_pct', 'admin_salary_fixed_pct', 'annual_salary', 'bonus_months', 'created_at', 'currency', 'discount_rate', 'electricity_cost', 'equity_ratio', 'fuel_cost', 'hours_per_shift', 'inflation_rate', 'insurance_rate', 'internet_cost', 'investment_buildings', 'investment_furniture', 'investment_lab_equipment', 'investment_land', 'investment_machinery', 'investment_miscellaneous', 'investment_site_development', 'investment_utilities', 'investment_vehicles', 'is_deleted', 'loan_amount', 'loan_rate', 'loan_years', 'monthly_rent', 'overhead_pct', 'pre_op_other', 'pre_op_training_pct', 'pre_op_trial_days', 'priority', 'project_lifetime_years', 'raw_material_cost_100pct', 'shifts_per_day', 'status', 'tax_rate', 'updated_at', 'version', 'water_cost', 'working_capital_months', 'working_days_per_year'),
    "purchase_requests": ('created_at', 'request_type', 'status'),
    "referral_links": ('created_at', 'default_org_role', 'is_active', 'used_count'),
    "roles": ('color_hex', 'created_at', 'is_system', 'updated_at'),
    "saved_filters": ('created_at', 'is_default'),
    "support_agents": ('created_at', 'is_active', 'updated_at'),
    "tenants": ('created_at', 'updated_at'),
    "ticket_abuse_reports": ('created_at', 'status'),
    "ticket_attachments": ('created_at',),
    "ticket_categories": ('color_hex', 'created_at', 'is_active'),
    "ticket_messages": ('created_at', 'is_deleted', 'is_internal_note'),
    "ticket_participants": ('added_at', 'role'),
    "ticket_roles": ('created_at', 'is_active'),
    "ticket_status_history": ('created_at',),
    "tickets": ('created_at', 'is_deleted', 'last_message_at', 'priority', 'reopened_count', 'status', 'updated_at'),
    "trash_purge_requests": ('created_at', 'status'),
    "user_org_tags": ('created_at',),
    "user_profiles": ('created_at', 'person_type', 'updated_at'),
    "user_role_assignments": ('assigned_at', 'is_active'),
    "user_ticket_access": ('updated_at',),
    "users": ('created_at', 'is_active', 'is_email_verified', 'role', 'updated_at'),
    "validation_rules": ('created_at', 'is_active', 'min_rows', 'rule_type', 'severity', 'updated_at'),
    "workflow_actions": ('actor_id', 'created_at', 'instance_id'),
    "workflow_instances": ('current_step', 'org_id', 'proposal_id', 'started_at', 'started_by', 'status'),
    "workflow_templates": ('created_at', 'is_default', 'org_id')
}

_UPGRADE = """
DO $$
DECLARE has_default boolean;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM "{t}" WHERE "{c}" IS NULL) THEN
    ALTER TABLE "{t}" ALTER COLUMN "{c}" SET NOT NULL;
  ELSE
    SELECT column_default IS NOT NULL INTO has_default FROM information_schema.columns
     WHERE table_schema = current_schema() AND table_name = '{t}' AND column_name = '{c}';
    IF has_default THEN
      UPDATE "{t}" SET "{c}" = DEFAULT WHERE "{c}" IS NULL;
      ALTER TABLE "{t}" ALTER COLUMN "{c}" SET NOT NULL;
    ELSE
      RAISE WARNING '021: {t}.{c} has NULL rows and no default - left nullable, review manually';
    END IF;
  END IF;
END $$;
"""


def upgrade() -> None:
    for table, columns in COLUMNS.items():
        for column in columns:
            op.execute(_UPGRADE.replace("{t}", table).replace("{c}", column))


def downgrade() -> None:
    for table, columns in COLUMNS.items():
        for column in columns:
            op.execute(f'ALTER TABLE "{table}" ALTER COLUMN "{column}" DROP NOT NULL')
