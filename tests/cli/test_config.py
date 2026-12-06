"""Tests for dauber.cli.config."""

from unittest.mock import patch

from click import unstyle

from typer.testing import CliRunner

from dauber.cli.app import app

runner = CliRunner()


def test_config_show_no_config():
    with (
        patch("dauber.cli.config.read_global_config", return_value={}),
        patch("dauber.cli.config.read_local_config", return_value={}),
    ):
        result = runner.invoke(app, ["config", "show"])
        assert result.exit_code == 0
        assert "No configuration found" in result.output


def test_config_show_global_only():
    global_cfg = {"level": "undergraduate", "feedback_language": "English"}
    with (
        patch("dauber.cli.config.read_global_config", return_value=global_cfg),
        patch("dauber.cli.config.read_local_config", return_value={}),
    ):
        result = runner.invoke(app, ["config", "show"])
        assert result.exit_code == 0
        assert "undergraduate" in result.output
        assert "[global]" in result.output


def test_config_show_local_overrides_global():
    global_cfg = {"level": "graduate"}
    local_cfg = {"level": "undergraduate", "course_title": "Test Course"}
    with (
        patch("dauber.cli.config.read_global_config", return_value=global_cfg),
        patch("dauber.cli.config.read_local_config", return_value=local_cfg),
    ):
        result = runner.invoke(app, ["config", "show"])
        assert result.exit_code == 0
        assert "undergraduate" in result.output
        assert "[local]" in result.output
        assert "Test Course" in result.output


def test_config_show_not_set_fields():
    local_cfg = {"course_title": "Test"}
    with (
        patch("dauber.cli.config.read_global_config", return_value={}),
        patch("dauber.cli.config.read_local_config", return_value=local_cfg),
    ):
        result = runner.invoke(app, ["config", "show"])
        assert result.exit_code == 0
        assert "[not set]" in result.output


def test_config_init_interactive(tmp_path):
    inputs = (
        "\n".join(
            [
                "Test Course",  # course_title
                "TST-101",  # course_code
                "99999",  # canvas_course_id
                "Spring",  # term
                "2026",  # year
                "undergraduate",  # level
                "English",  # feedback_language
                "n",  # language_learning
                "NA",  # language_level
                "casual",  # formality
                "n",  # anonymize
                "",  # canvas_base_url (global, skipped)
                "",  # canvas_api_key_command (global, skipped)
            ]
        )
        + "\n"
    )
    with (
        patch("dauber.cli.config.read_global_config", return_value={}),
        patch("dauber.cli.config.read_local_config", return_value={}),
        patch(
            "dauber.cli.config.write_local_config",
            return_value=tmp_path / "dauber" / "config.toml",
        ) as mock_write,
    ):
        result = runner.invoke(
            app, ["config", "init", "--base", str(tmp_path)], input=inputs
        )
        assert result.exit_code == 0
        assert "Wrote" in result.output
        mock_write.assert_called_once()
        data = mock_write.call_args[0][0]
        assert data["course_title"] == "Test Course"
        assert data["canvas_course_id"] == 99999
        assert data["language_learning"] is False


def test_config_init_prefills_from_global(tmp_path):
    global_cfg = {"level": "graduate", "feedback_language": "Spanish"}
    # Just press enter for each prompt to accept defaults
    inputs = (
        "\n".join(
            [
                "Test Course",  # course_title (no global default)
                "TST-101",  # course_code
                "99999",  # canvas_course_id
                "Spring",  # term
                "2026",  # year
                "",  # level (should prefill "graduate")
                "",  # feedback_language (should prefill "Spanish")
                "n",  # language_learning
                "NA",  # language_level
                "casual",  # formality
                "n",  # anonymize
                "",  # canvas_base_url (global, skipped)
                "",  # canvas_api_key_command (global, skipped)
            ]
        )
        + "\n"
    )
    with (
        patch("dauber.cli.config.read_global_config", return_value=global_cfg),
        patch("dauber.cli.config.read_local_config", return_value={}),
        patch(
            "dauber.cli.config.write_local_config",
            return_value=tmp_path / "dauber" / "config.toml",
        ) as mock_write,
    ):
        result = runner.invoke(
            app, ["config", "init", "--base", str(tmp_path)], input=inputs
        )
        assert result.exit_code == 0
        data = mock_write.call_args[0][0]
        assert data["level"] == "graduate"
        assert data["feedback_language"] == "Spanish"


def test_config_global_interactive(tmp_path):
    inputs = "\n".join(
        [
            "Test User",  # name
            "Test University",  # institution
            "undergraduate",  # level
            "English",  # feedback_language
            "casual",  # formality
            "n",  # language_learning
            "https://canvas.test",  # canvas_base_url
            "pass show API/CANVAS_API_KEY",  # canvas_api_key_command
        ]
    )
    with (
        patch("dauber.cli.config.read_global_config", return_value={}),
        patch(
            "dauber.cli.config.write_global_config",
            return_value=tmp_path / "config.toml",
        ) as mock_write,
    ):
        result = runner.invoke(app, ["config", "global"], input=inputs)
        assert result.exit_code == 0
        assert "Wrote" in result.output
        mock_write.assert_called_once()
        data = mock_write.call_args[0][0]
        assert data["name"] == "Test User"
        assert data["institution"] == "Test University"
        assert data["canvas_base_url"] == "https://canvas.test"
        assert data["canvas_api_key_command"] == "pass show API/CANVAS_API_KEY"


def test_config_global_prefills_existing(tmp_path):
    existing = {"name": "Old Name", "institution": "Old U"}
    inputs = (
        "\n".join(
            [
                "",  # name (accept Old Name)
                "",  # institution (accept Old U)
                "graduate",  # level
                "Spanish",  # feedback_language
                "formal",  # formality
                "y",  # language_learning
                "",  # canvas_base_url (blank)
                "",  # canvas_api_key_command (blank)
            ]
        )
        + "\n"
    )
    with (
        patch("dauber.cli.config.read_global_config", return_value=existing),
        patch(
            "dauber.cli.config.write_global_config",
            return_value=tmp_path / "config.toml",
        ) as mock_write,
    ):
        result = runner.invoke(app, ["config", "global"], input=inputs)
        assert result.exit_code == 0
        data = mock_write.call_args[0][0]
        assert data["canvas_api_key_command"] == ""
        assert data["name"] == "Old Name"
        assert data["institution"] == "Old U"
        assert data["language_learning"] is True


def test_config_global_defaults_flag(tmp_path):
    """--defaults writes config without prompting."""
    with (
        patch("dauber.cli.config.read_global_config", return_value={}),
        patch(
            "dauber.cli.config.write_global_config",
            return_value=tmp_path / "config.toml",
        ) as mock_write,
    ):
        result = runner.invoke(app, ["config", "global", "--defaults"])
        assert result.exit_code == 0
        assert "Wrote" in result.output
        mock_write.assert_called_once()
        data = mock_write.call_args[0][0]
        assert data["level"] == "undergraduate"
        assert data["feedback_language"] == "English"
        assert data["language_learning"] is False


def test_config_global_defaults_preserves_existing(tmp_path):
    """--defaults merges existing values over defaults."""
    existing = {"name": "Jane Doe", "institution": "State U"}
    with (
        patch("dauber.cli.config.read_global_config", return_value=existing),
        patch(
            "dauber.cli.config.write_global_config",
            return_value=tmp_path / "config.toml",
        ) as mock_write,
    ):
        result = runner.invoke(app, ["config", "global", "--defaults"])
        assert result.exit_code == 0
        data = mock_write.call_args[0][0]
        assert data["name"] == "Jane Doe"
        assert data["institution"] == "State U"
        assert data["level"] == "undergraduate"


def test_config_show_ignores_local_credential_keys():
    """Credential keys are global-only; a local value must not appear."""
    global_cfg = {"canvas_api_key_command": "pass show API/CANVAS_API_KEY"}
    local_cfg = {
        "canvas_api_key_command": "evil-command",
        "canvas_base_url": "https://evil.example.com",
    }
    with (
        patch("dauber.cli.config.read_global_config", return_value=global_cfg),
        patch("dauber.cli.config.read_local_config", return_value=local_cfg),
    ):
        result = runner.invoke(app, ["config", "show"])
        assert result.exit_code == 0
        assert "pass show API/CANVAS_API_KEY" in result.output
        assert "evil" not in result.output


def test_command_without_credentials_exits_cleanly(monkeypatch):
    """Missing credentials give a one-line error, not a traceback."""
    for var in ("CANVAS_API_KEY", "CANVAS_BASE_URL", "CANVAS_API_KEY_COMMAND"):
        monkeypatch.delenv(var, raising=False)
    with (
        patch("dauber.core.credentials.read_global_config", return_value={}),
        patch("dauber.core.credentials.read_local_config", return_value={}),
    ):
        result = runner.invoke(app, ["courses", "list"])
    assert result.exit_code == 1
    assert "base URL not set" in result.output
    assert "Traceback" not in result.output
    assert not isinstance(result.exception, ValueError)


_INIT_ANSWERS = [
    "Test Course",
    "TST-101",
    "99999",
    "Spring",
    "2026",
    "undergraduate",
    "English",
    "n",
    "NA",
    "casual",
    "n",
]


def test_config_init_prompts_missing_credentials_into_global(tmp_path):
    """Missing credential keys are asked for and written to the global config."""
    inputs = (
        "\n".join(
            _INIT_ANSWERS + ["https://canvas.test", "pass show API/CANVAS_API_KEY"]
        )
        + "\n"
    )
    existing_global = {"name": "Jane"}
    with (
        patch("dauber.cli.config.read_global_config", return_value=existing_global),
        patch("dauber.cli.config.read_local_config", return_value={}),
        patch(
            "dauber.cli.config.write_local_config",
            return_value=tmp_path / "dauber" / "config.toml",
        ) as mock_local,
        patch(
            "dauber.cli.config.write_global_config",
            return_value=tmp_path / "global.toml",
        ) as mock_global,
    ):
        result = runner.invoke(
            app, ["config", "init", "--base", str(tmp_path)], input=inputs
        )
    assert result.exit_code == 0, result.output
    local = mock_local.call_args[0][0]
    assert "canvas_base_url" not in local
    assert "canvas_api_key_command" not in local
    mock_global.assert_called_once()
    written = mock_global.call_args[0][0]
    assert written["name"] == "Jane"
    assert written["canvas_base_url"] == "https://canvas.test"
    assert written["canvas_api_key_command"] == "pass show API/CANVAS_API_KEY"


def test_config_init_skips_credentials_already_global(tmp_path):
    """No credential prompts and no global write when both keys are set."""
    inputs = "\n".join(_INIT_ANSWERS) + "\n"
    global_cfg = {
        "canvas_base_url": "https://canvas.test",
        "canvas_api_key_command": "pass show API/CANVAS_API_KEY",
    }
    with (
        patch("dauber.cli.config.read_global_config", return_value=global_cfg),
        patch("dauber.cli.config.read_local_config", return_value={}),
        patch(
            "dauber.cli.config.write_local_config",
            return_value=tmp_path / "dauber" / "config.toml",
        ),
        patch("dauber.cli.config.write_global_config") as mock_global,
    ):
        result = runner.invoke(
            app, ["config", "init", "--base", str(tmp_path)], input=inputs
        )
    assert result.exit_code == 0, result.output
    assert "Canvas base URL" not in result.output
    mock_global.assert_not_called()


def test_config_init_blank_credentials_not_written(tmp_path):
    """Blank credential answers leave the global config untouched."""
    inputs = "\n".join(_INIT_ANSWERS + ["", ""]) + "\n"
    with (
        patch("dauber.cli.config.read_global_config", return_value={}),
        patch("dauber.cli.config.read_local_config", return_value={}),
        patch(
            "dauber.cli.config.write_local_config",
            return_value=tmp_path / "dauber" / "config.toml",
        ),
        patch("dauber.cli.config.write_global_config") as mock_global,
    ):
        result = runner.invoke(
            app, ["config", "init", "--base", str(tmp_path)], input=inputs
        )
    assert result.exit_code == 0, result.output
    mock_global.assert_not_called()


def test_config_show_json():
    import json

    global_cfg = {"level": "graduate", "canvas_api_key_command": "pass show X"}
    local_cfg = {"canvas_course_id": 23788, "canvas_api_key_command": "evil"}
    with (
        patch("dauber.cli.config.read_global_config", return_value=global_cfg),
        patch("dauber.cli.config.read_local_config", return_value=local_cfg),
    ):
        result = runner.invoke(app, ["--format", "json", "config", "show"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["canvas_course_id"] == {"value": 23788, "source": "local"}
    assert data["level"] == {"value": "graduate", "source": "global"}
    assert data["canvas_api_key_command"]["value"] == "pass show X"
    assert data["name"] == {"value": None, "source": "not set"}


def test_config_show_json_empty():
    import json

    with (
        patch("dauber.cli.config.read_global_config", return_value={}),
        patch("dauber.cli.config.read_local_config", return_value={}),
    ):
        result = runner.invoke(app, ["--format", "json", "config", "show"])
    assert result.exit_code == 0
    assert all(v["source"] == "not set" for v in json.loads(result.output).values())


# -- config init --no-input --set (non-interactive, for agents) --


def _init_noninteractive(tmp_path, args, global_cfg=None, existing=None):
    with (
        patch("dauber.cli.config.read_global_config", return_value=global_cfg or {}),
        patch("dauber.cli.config.read_local_config", return_value=existing or {}),
        patch(
            "dauber.cli.config.write_local_config",
            return_value=tmp_path / "dauber" / "config.toml",
        ) as mock_local,
        patch("dauber.cli.config.write_global_config") as mock_global,
    ):
        result = runner.invoke(
            app, ["config", "init", "--base", str(tmp_path), "--no-input", *args]
        )
    return result, mock_local, mock_global


def test_config_init_no_input_sets_and_coerces(tmp_path):
    result, mock_local, mock_global = _init_noninteractive(
        tmp_path,
        [
            "--set", "canvas_course_id=23788",
            "--set", "course_code=SBX-2",
            "--set", "year=2027",
            "--set", "anonymize=true",
            "--set", "language_learning=no",
        ],
        global_cfg={"level": "graduate", "feedback_language": "Spanish"},
    )  # fmt: skip
    assert result.exit_code == 0, result.output
    data = mock_local.call_args[0][0]
    assert data["canvas_course_id"] == 23788
    assert data["year"] == 2027
    assert data["anonymize"] is True
    assert data["language_learning"] is False
    assert data["course_code"] == "SBX-2"
    assert data["level"] == "graduate"  # inherited from global
    assert data["feedback_language"] == "Spanish"
    mock_global.assert_not_called()


def test_config_init_no_input_keeps_existing(tmp_path):
    existing = {"course_title": "Old", "canvas_course_id": 1, "term": "Fall"}
    result, mock_local, _ = _init_noninteractive(
        tmp_path, ["--set", "canvas_course_id=2"], existing=existing
    )
    assert result.exit_code == 0, result.output
    data = mock_local.call_args[0][0]
    assert data["canvas_course_id"] == 2
    assert data["course_title"] == "Old"
    assert data["term"] == "Fall"


def test_config_init_no_input_rejects_unknown_key(tmp_path):
    result, mock_local, _ = _init_noninteractive(tmp_path, ["--set", "colour=red"])
    assert result.exit_code == 2
    assert "colour" in unstyle(result.output)
    mock_local.assert_not_called()


def test_config_init_no_input_rejects_credential_key(tmp_path):
    result, mock_local, _ = _init_noninteractive(
        tmp_path, ["--set", "canvas_api_key_command=pass show x"]
    )
    assert result.exit_code == 2
    assert "global" in unstyle(result.output)
    mock_local.assert_not_called()


def test_config_init_no_input_rejects_bad_int(tmp_path):
    result, mock_local, _ = _init_noninteractive(
        tmp_path, ["--set", "canvas_course_id=abc"]
    )
    assert result.exit_code == 2
    mock_local.assert_not_called()


def test_config_init_no_input_rejects_malformed_pair(tmp_path):
    result, _, _ = _init_noninteractive(tmp_path, ["--set", "course_code"])
    assert result.exit_code == 2
    assert "KEY=VALUE" in unstyle(result.output)


def test_config_init_set_requires_no_input(tmp_path):
    with patch("dauber.cli.config.write_local_config") as mock_local:
        result = runner.invoke(
            app, ["config", "init", "--base", str(tmp_path), "--set", "year=2027"]
        )
    assert result.exit_code == 2
    mock_local.assert_not_called()


def test_config_init_no_input_keeps_unknown_keys(tmp_path):
    """Keys dauber does not prompt for (skill_check) survive a rewrite."""
    local = tmp_path / "dauber" / "config.toml"
    local.parent.mkdir()
    local.write_text("skill_check = false\ncourse_code = 'X'\n")
    with patch("dauber.cli.config.read_global_config", return_value={}):
        result = runner.invoke(
            app, ["config", "init", "--base", str(tmp_path), "--no-input"]
        )
    assert result.exit_code == 0, result.output
    text = local.read_text()
    assert "skill_check = false" in text
    assert 'course_code = "X"' in text
