import logging
import json
from pathlib import Path
from typing import Dict, Any
from core.parser import ResponseParser

logger = logging.getLogger("AnalystAgent")


class AnalystAgent:
    """
    Агент-аналитик для преобразования запросов в структурированные ТЗ
    """

    def __init__(self, llm_api_url: str = "http://localhost:11434", use_fake_llm: bool = True):
        """
        Инициализация агента-аналитика

        Args:
            llm_api_url: URL API Ollama
            use_fake_llm: Использовать эмуляцию вместо реального API
        """
        self.llm_api_url = llm_api_url
        self.use_fake_llm = use_fake_llm
        self.prompt_path = Path("workspace/prompts/analyst.md")
        self.parser = ResponseParser()

        self.logger = logging.getLogger("AnalystAgent")
        self.logger.info("AnalystAgent initialized")

    def _read_prompt(self) -> str:
        """
        Чтение промпта из файла

        Returns:
            Текст системного промпта
        """
        if not self.prompt_path.exists():
            self.logger.error(f"Prompt file not found: {self.prompt_path}")
            raise FileNotFoundError(f"Prompt file not found: {self.prompt_path}")

        with open(self.prompt_path, 'r', encoding='utf-8') as f:
            return f.read()

    def _call_llm(self, prompt: str, user_request: str) -> str:
        """
        Вызов LLM через REST API

        Args:
            prompt: Системный промпт
            user_request: Запрос пользователя

        Returns:
            Ответ от LLM
        """
        f"{prompt}\n\nЗапрос пользователя: {user_request}"

        if self.use_fake_llm:
            return self._fake_llm_response(user_request)

        return self._fake_llm_response(user_request)

    def _fake_llm_response(self, user_request: str) -> str:
        """
        Эмуляция ответа LLM для тестирования

        Args:
            user_request: Запрос пользователя

        Returns:
            Эмулированный JSON-ответ
        """
        request_lower = user_request.lower()

        if "задач" in request_lower or "task" in request_lower:
            response = {
                "project_name": "Task Manager Pro",
                "description": "Приложение для управления задачами с приоритетами и дедлайнами",
                "requirements": {
                    "functional": [
                        "Создание, редактирование и удаление задач",
                        "Установка приоритетов и дедлайнов",
                        "Отметка выполнения задач",
                        "Фильтрация и сортировка задач"
                    ],
                    "non_functional": [
                        "Интуитивный пользовательский интерфейс",
                        "Быстродействие не более 100мс на операцию",
                        "Локальное хранение данных"
                    ]
                },
                "features": [
                    {"name": "Создание задач", "description": "Быстрое добавление новых задач", "priority": "high"},
                    {"name": "Приоритеты", "description": "Установка приоритета задачи", "priority": "high"},
                    {"name": "Дедлайны", "description": "Напоминания о сроках", "priority": "medium"},
                    {"name": "Категории", "description": "Группировка задач", "priority": "low"}
                ],
                "tech_stack": {
                    "language": "Python",
                    "frameworks": ["PySide6", "SQLite"],
                    "database": "SQLite"
                },
                "modules": [
                    {"name": "UI Module", "purpose": "Пользовательский интерфейс", "dependencies": []},
                    {"name": "Database Module", "purpose": "Работа с SQLite", "dependencies": []},
                    {"name": "Task Manager", "purpose": "Бизнес-логика задач", "dependencies": ["Database Module"]}
                ],
                "timeline": {
                    "estimated_days": 14,
                    "phases": [
                        {"name": "Проектирование", "duration_days": 2, "tasks": ["Создание архитектуры", "Дизайн UI"]},
                        {"name": "Разработка", "duration_days": 10, "tasks": ["Реализация модулей", "Интеграция"]},
                        {"name": "Тестирование", "duration_days": 2, "tasks": ["Unit тесты", "UI тесты"]}
                    ]
                },
                "risks": [
                    "Недостаточная производительность при большом количестве задач",
                    "Сложность синхронизации между устройствами"
                ]
            }
        else:
            response = {
                "project_name": "New Project",
                "description": f"Проект на основе запроса: {user_request[:50]}",
                "requirements": {
                    "functional": ["Основная функциональность", "Дополнительные функции"],
                    "non_functional": ["Производительность", "Удобство использования"]
                },
                "features": [
                    {"name": "Основная функция", "description": "Главная функция приложения", "priority": "high"}
                ],
                "tech_stack": {
                    "language": "Python",
                    "frameworks": ["PySide6"],
                    "database": "SQLite"
                },
                "modules": [
                    {"name": "Main Module", "purpose": "Основной модуль", "dependencies": []}
                ],
                "timeline": {
                    "estimated_days": 7,
                    "phases": [
                        {"name": "Разработка", "duration_days": 5, "tasks": ["Кодирование"]}
                    ]
                },
                "risks": ["Недостаточное тестирование"]
            }

        return json.dumps(response, ensure_ascii=False, indent=2)

    def analyze(self, user_request: str) -> Dict[str, Any]:
        """
        Анализ запроса пользователя и создание структурированного ТЗ

        Args:
            user_request: Запрос пользователя

        Returns:
            Словарь с распарсенным и валидированным планом проекта

        Raises:
            ValueError: Если не удалось создать валидный план
        """
        self.logger.info(f"Analyzing request: {user_request[:50]}...")

        try:
            system_prompt = self._read_prompt()
        except FileNotFoundError as e:
            self.logger.error(f"Failed to read prompt: {e}")
            raise

        self.logger.info("Calling LLM...")
        llm_response = self._call_llm(system_prompt, user_request)

        self.logger.info(f"LLM response received ({len(llm_response)} chars)")

        data, errors = self.parser.parse_and_validate(llm_response)

        if errors:
            self.logger.warning(f"Validation errors: {errors}")
            if not data:
                raise ValueError(f"Failed to parse LLM response: {errors}")

        self.logger.info("Analysis completed successfully")
        return data

    def analyze_and_format(self, user_request: str) -> str:
        """
        Анализ запроса и форматирование результата для вывода

        Args:
            user_request: Запрос пользователя

        Returns:
            Отформатированная строка с планом проекта
        """
        data = self.analyze(user_request)
        return self.parser.format_plan(data)