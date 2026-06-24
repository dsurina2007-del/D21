import json
import logging
from typing import Dict, Any, List, Tuple
from datetime import datetime
from pathlib import Path

logger = logging.getLogger("Parser")


class JSONSchemaValidator:
    """Валидатор JSON-схемы для ответов аналитика"""

    REQUIRED_FIELDS = [
        "project_name",
        "description",
        "requirements",
        "features",
        "tech_stack",
        "modules"
    ]

    REQUIREMENT_FIELDS = {
        "requirements": ["functional", "non_functional"],
        "tech_stack": ["language", "frameworks", "database"]
    }

    @classmethod
    def validate(cls, data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """Проверка обязательных полей JSON-схемы"""
        errors = []

        for field in cls.REQUIRED_FIELDS:
            if field not in data:
                errors.append(f"Missing required field: {field}")

        for parent_field, child_fields in cls.REQUIREMENT_FIELDS.items():
            if parent_field in data and isinstance(data[parent_field], dict):
                for child_field in child_fields:
                    if child_field not in data[parent_field]:
                        errors.append(f"Missing required field: {parent_field}.{child_field}")

        if "features" in data and not isinstance(data["features"], list):
            errors.append("Field 'features' must be a list")

        if "modules" in data and not isinstance(data["modules"], list):
            errors.append("Field 'modules' must be a list")

        if "features" in data and isinstance(data["features"], list):
            valid_priorities = ["high", "medium", "low"]
            for i, feature in enumerate(data["features"]):
                if isinstance(feature, dict):
                    priority = feature.get("priority", "").lower()
                    if priority and priority not in valid_priorities:
                        errors.append(f"Feature {i}: invalid priority '{priority}'")

        is_valid = len(errors) == 0
        return is_valid, errors

    @classmethod
    def log_invalid_response(cls, response: str, errors: List[str]):
        """Логирование невалидных ответов"""
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)

        log_file = log_dir / "invalid_responses.log"

        timestamp = datetime.now().isoformat()

        with open(log_file, 'a', encoding='utf-8') as f:
            f.write(f"\n{'=' * 80}\n")
            f.write(f"Timestamp: {timestamp}\n")
            f.write(f"Errors: {', '.join(errors)}\n")
            f.write(f"Response:\n{response[:500]}...\n")
            f.write(f"{'=' * 80}\n")

        logger.warning(f"Invalid response logged to {log_file}")


class ResponseParser:
    """Парсер ответов от LLM"""

    @staticmethod
    def extract_json(text: str) -> Dict[str, Any]:
        """Извлечение JSON из текста ответа"""
        text = text.strip()

        if text.startswith("```"):
            lines = text.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            text = "\n".join(lines)

        if "{" not in text:
            raise ValueError("No JSON found in response")

        start_idx = text.find("{")
        end_idx = text.rfind("}") + 1

        if start_idx == -1 or end_idx <= start_idx:
            raise ValueError("Invalid JSON structure")

        json_str = text[start_idx:end_idx]

        try:
            data = json.loads(json_str)
            return data
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error: {e}")
            raise ValueError(f"Invalid JSON: {e}")

    @staticmethod
    def parse_and_validate(response: str) -> Tuple[Dict[str, Any], List[str]]:
        """Парсинг и валидация ответа"""
        errors = []

        try:
            data = ResponseParser.extract_json(response)
        except ValueError as e:
            JSONSchemaValidator.log_invalid_response(response, [str(e)])
            return {}, [str(e)]

        is_valid, schema_errors = JSONSchemaValidator.validate(data)

        if not is_valid:
            JSONSchemaValidator.log_invalid_response(response, schema_errors)
            errors.extend(schema_errors)

        return data, errors

    @staticmethod
    def format_plan(data: Dict[str, Any]) -> str:
        """Форматирование плана для вывода в консоль"""
        lines = []
        lines.append(f"\n{'=' * 60}")
        lines.append(f"📋 ПРОЕКТ: {data.get('project_name', 'Unknown')}")
        lines.append(f"{'=' * 60}")
        lines.append(f"\n📝 Описание: {data.get('description', 'N/A')}")

        requirements = data.get("requirements", {})
        if requirements:
            lines.append(f"\n📌 Функциональные требования:")
            for req in requirements.get("functional", []):
                lines.append(f"  • {req}")

            lines.append(f"\n📌 Нефункциональные требования:")
            for req in requirements.get("non_functional", []):
                lines.append(f"  • {req}")

        features = data.get("features", [])
        if features:
            lines.append(f"\n🚀 Основные функции:")
            for feature in features:
                priority_icon = {
                    "high": "🔴",
                    "medium": "🟡",
                    "low": "🟢"
                }.get(feature.get("priority", "").lower(), "⚪")
                lines.append(f"  {priority_icon} {feature.get('name', 'Unknown')}")

        tech_stack = data.get("tech_stack", {})
        if tech_stack:
            lines.append(f"\n🛠 Технологический стек:")
            lines.append(f"  Язык: {tech_stack.get('language', 'N/A')}")
            frameworks = tech_stack.get("frameworks", [])
            if frameworks:
                lines.append(f"  Фреймворки: {', '.join(frameworks)}")
            lines.append(f"  База данных: {tech_stack.get('database', 'N/A')}")

        modules = data.get("modules", [])
        if modules:
            lines.append(f"\n📦 Модули:")
            for module in modules:
                lines.append(f"  • {module.get('name', 'Unknown')} - {module.get('purpose', '')}")

        timeline = data.get("timeline", {})
        if timeline:
            lines.append(f"\n⏱ Сроки:")
            lines.append(f"  Общая оценка: {timeline.get('estimated_days', 'N/A')} дней")

        lines.append(f"\n{'=' * 60}\n")

        return "\n".join(lines)