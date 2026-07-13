from tortoise import fields, models

from .base import TimestampMixin


class TestingRequirement(models.Model, TimestampMixin):
    id = fields.CharField(max_length=64, pk=True)
    title = fields.CharField(max_length=255, index=True)
    module = fields.CharField(max_length=120, default="", index=True)
    source_type = fields.CharField(max_length=40, default="text")
    content = fields.TextField(default="")
    business_rules = fields.TextField(default="")
    risk_points = fields.TextField(default="")
    function_points = fields.TextField(default="")
    status = fields.CharField(max_length=40, default="draft", index=True)
    prompt_template_id = fields.CharField(max_length=120, default="template-default-v1")

    class Meta:
        table = "testing_requirement"


class TestingCase(models.Model, TimestampMixin):
    id = fields.CharField(max_length=64, pk=True)
    batch_id = fields.CharField(max_length=64, null=True, index=True)
    requirement_id = fields.CharField(max_length=64, index=True)
    title = fields.CharField(max_length=255, index=True)
    precondition = fields.TextField(default="")
    steps = fields.TextField(default="")
    expected_result = fields.TextField(default="")
    type = fields.CharField(max_length=40, default="functional", index=True)
    case_level = fields.CharField(max_length=20, default="P1", index=True)
    review_status = fields.CharField(max_length=40, default="pending", index=True)
    quality_score = fields.IntField(null=True)
    test_result = fields.CharField(max_length=40, null=True, index=True)
    source = fields.CharField(max_length=40, default="manual", index=True)

    class Meta:
        table = "testing_case"


class TestingReviewRecord(models.Model):
    id = fields.CharField(max_length=64, pk=True)
    case_id = fields.CharField(max_length=64, index=True)
    status = fields.CharField(max_length=40, index=True)
    reviewer = fields.CharField(max_length=120, default="")
    comment = fields.TextField(default="")
    created_at = fields.DatetimeField(auto_now_add=True, index=True)

    class Meta:
        table = "testing_review_record"


class TestingFeedback(models.Model):
    id = fields.CharField(max_length=64, pk=True)
    case_id = fields.CharField(max_length=64, index=True)
    requirement_id = fields.CharField(max_length=64, index=True)
    result = fields.CharField(max_length=40, index=True)
    category = fields.CharField(max_length=80, index=True)
    remark = fields.TextField(default="")
    request_snapshot = fields.JSONField(null=True)
    response_snapshot = fields.JSONField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True, index=True)

    class Meta:
        table = "testing_feedback"


class TestingExecutionRecord(models.Model):
    id = fields.CharField(max_length=64, pk=True)
    case_id = fields.CharField(max_length=64, index=True)
    requirement_id = fields.CharField(max_length=64, index=True)
    result = fields.CharField(max_length=40, index=True)
    category = fields.CharField(max_length=80, default="", index=True)
    remark = fields.TextField(default="")
    created_at = fields.DatetimeField(auto_now_add=True, index=True)

    class Meta:
        table = "testing_execution_record"


class TestingPendingCaseBatch(models.Model):
    id = fields.CharField(max_length=64, pk=True)
    task_id = fields.CharField(max_length=64, default="", index=True)
    source_type = fields.CharField(max_length=40, default="requirement", index=True)
    source_id = fields.CharField(max_length=64, null=True, index=True)
    source_title = fields.CharField(max_length=255, default="")
    cases = fields.JSONField(default=list)
    case_count = fields.IntField(default=0)
    created_at = fields.DatetimeField(auto_now_add=True, index=True)

    class Meta:
        table = "testing_pending_case_batch"


class TestingAiTask(models.Model, TimestampMixin):
    id = fields.CharField(max_length=64, pk=True)
    task_type = fields.CharField(max_length=80, default="", index=True)
    source_type = fields.CharField(max_length=40, default="", index=True)
    source_id = fields.CharField(max_length=64, default="", index=True)
    source_title = fields.CharField(max_length=255, default="")
    status = fields.CharField(max_length=40, default="running", index=True)
    input_snapshot = fields.JSONField(null=True)
    output_snapshot = fields.JSONField(null=True)
    output_count = fields.IntField(default=0)
    error_message = fields.TextField(default="")
    duration_ms = fields.IntField(default=0)

    class Meta:
        table = "testing_ai_task"


class ApiTestEnvironment(models.Model, TimestampMixin):
    id = fields.CharField(max_length=64, pk=True)
    name = fields.CharField(max_length=120, index=True)
    base_url = fields.CharField(max_length=500, default="")
    variables = fields.JSONField(default=dict)
    description = fields.TextField(default="")
    base_url_modules = fields.JSONField(default=list)
    variable_rows = fields.JSONField(default=list)

    class Meta:
        table = "api_test_environment"


class ApiDefinition(models.Model, TimestampMixin):
    id = fields.CharField(max_length=64, pk=True)
    name = fields.CharField(max_length=255, index=True)
    description = fields.TextField(default="")
    method = fields.CharField(max_length=20, default="GET", index=True)
    path = fields.CharField(max_length=500, index=True)
    headers = fields.JSONField(default=dict)
    parameters = fields.JSONField(default=list)
    body_schema = fields.JSONField(null=True)
    body_type = fields.CharField(max_length=80, default="json")
    auth_type = fields.CharField(max_length=40, default="none", index=True)
    auth_config = fields.JSONField(default=dict)
    business_rules = fields.TextField(default="")
    created_by = fields.IntField(null=True, index=True)

    class Meta:
        table = "api_definition"


class ApiTestCase(models.Model, TimestampMixin):
    id = fields.CharField(max_length=64, pk=True)
    api_id = fields.CharField(max_length=64, index=True)
    case_name = fields.CharField(max_length=255, index=True)
    case_type = fields.CharField(max_length=40, default="positive", index=True)
    priority = fields.CharField(max_length=20, default="P1", index=True)
    description = fields.TextField(default="")
    enabled = fields.BooleanField(default=True, index=True)
    request = fields.JSONField(default=dict)
    expected = fields.JSONField(default=dict)
    source = fields.CharField(max_length=40, default="manual", index=True)

    class Meta:
        table = "api_test_case"


class ApiTestRun(models.Model):
    id = fields.CharField(max_length=64, pk=True)
    api_id = fields.CharField(max_length=64, null=True, index=True)
    api_name = fields.CharField(max_length=255, null=True)
    environment_id = fields.CharField(max_length=64, index=True)
    environment_name = fields.CharField(max_length=120, null=True)
    total = fields.IntField(default=0)
    passed = fields.IntField(default=0)
    failed = fields.IntField(default=0)
    pass_rate = fields.FloatField(default=0)
    started_at = fields.DatetimeField(index=True)
    finished_at = fields.DatetimeField(null=True)

    class Meta:
        table = "api_test_run"


class ApiTestCaseResult(models.Model):
    id = fields.CharField(max_length=64, pk=True)
    run_id = fields.CharField(max_length=64, index=True)
    case_id = fields.CharField(max_length=64, null=True, index=True)
    case_name = fields.CharField(max_length=255, null=True)
    passed = fields.BooleanField(default=False, index=True)
    duration_ms = fields.IntField(default=0)
    error_message = fields.TextField(null=True)
    request_snapshot = fields.JSONField(default=dict)
    response_snapshot = fields.JSONField(default=dict)
    assertion_results = fields.JSONField(default=list)

    class Meta:
        table = "api_test_case_result"


class ApiPendingCaseBatch(models.Model):
    id = fields.CharField(max_length=64, pk=True)
    task_id = fields.CharField(max_length=64, default="", index=True)
    api_id = fields.CharField(max_length=64, null=True, index=True)
    api_name = fields.CharField(max_length=255, default="")
    cases = fields.JSONField(default=list)
    case_count = fields.IntField(default=0)
    created_at = fields.DatetimeField(auto_now_add=True, index=True)

    class Meta:
        table = "api_pending_case_batch"


class TestAccountRegisterTask(models.Model, TimestampMixin):
    id = fields.CharField(max_length=64, pk=True)
    name = fields.CharField(max_length=255, default="", index=True)
    env = fields.CharField(max_length=60, default="test", index=True)
    base_url = fields.CharField(max_length=500, default="")
    register_path = fields.CharField(max_length=255, default="/uc/register/email")
    email_prefix = fields.CharField(max_length=120, default="hb_test", index=True)
    email_domain = fields.CharField(max_length=120, default="163.com")
    start_number = fields.IntField(default=1)
    number_width = fields.IntField(default=4)
    batch_size = fields.IntField(default=10)
    concurrency = fields.IntField(default=1)
    default_password = fields.CharField(max_length=255, default="Test123456")
    simulate = fields.BooleanField(default=True, index=True)
    status = fields.CharField(max_length=40, default="pending", index=True)
    total_count = fields.IntField(default=0)
    success_count = fields.IntField(default=0)
    failed_count = fields.IntField(default=0)
    error_message = fields.TextField(default="")
    created_by = fields.IntField(null=True, index=True)
    started_at = fields.DatetimeField(null=True)
    finished_at = fields.DatetimeField(null=True)

    class Meta:
        table = "test_account_register_task"


class TestAccountRegisterResult(models.Model):
    id = fields.CharField(max_length=64, pk=True)
    task_id = fields.CharField(max_length=64, index=True)
    email = fields.CharField(max_length=255, index=True)
    password = fields.CharField(max_length=255, default="")
    uid = fields.CharField(max_length=80, default="", index=True)
    token = fields.TextField(default="")
    env = fields.CharField(max_length=60, default="test", index=True)
    status = fields.CharField(max_length=40, default="pending", index=True)
    error_message = fields.TextField(default="")
    request_payload = fields.JSONField(default=dict)
    response_body = fields.JSONField(null=True)
    registered_at = fields.DatetimeField(null=True, index=True)
    created_at = fields.DatetimeField(auto_now_add=True, index=True)

    class Meta:
        table = "test_account_register_result"
