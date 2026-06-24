#!/usr/bin/env python3
"""
Точка входа в систему Local AI Factory
"""

import sys
import json
import logging
from pathlib import Path
from core.orchestrator import Orchestrator
from core.parser import ResponseParser

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Main")


def print_menu():
    """Вывести меню"""
    print("\n" + "=" * 50)
    print(" Local AI Factory - MCP Server")
    print("=" * 50)
    print("1. Запустить агента")
    print("2. Остановить агента")
    print("3. Статус агента")
    print("4. Список агентов")
    print("5. Отправить сообщение агенту")
    print("6. Отправить сообщение (через LLM)")
    print("7. Общая память")
    print("8.  Анализ запроса (Analyst)")
    print("9. Выход")
    print("=" * 50)


def main():
    use_fake_llm = "--real" not in sys.argv

    print(f"🚀 Initializing Local AI Factory...")
    print(f"Mode: {'FakeLLM (emulation)' if use_fake_llm else 'Ollama (real)'}")

    orchestrator = Orchestrator(
        workspace_path="workspace",
        use_fake_llm=use_fake_llm
    )

    orchestrator.register_agent(
        agent_name="test_agent",
        agent_script=str(Path("agents/test_agent.py").absolute())
    )

    try:
        while True:
            print_menu()
            choice = input("\nВыберите действие: ").strip()

            if choice == "1":
                agent_name = input("Имя агента: ").strip()
                if orchestrator.launch_agent(agent_name):
                    print(f" Агент '{agent_name}' запущен")
                else:
                    print(f" Не удалось запустить агента '{agent_name}'")

            elif choice == "2":
                agent_name = input("Имя агента: ").strip()
                if orchestrator.stop_agent(agent_name):
                    print(f" Агент '{agent_name}' остановлен")
                else:
                    print(f" Не удалось остановить агента '{agent_name}'")

            elif choice == "3":
                agent_name = input("Имя агента: ").strip()
                status = orchestrator.get_agent_status(agent_name)
                print(f"\nСтатус агента '{agent_name}':")
                print(json.dumps(status, indent=2, ensure_ascii=False))

            elif choice == "4":
                agents = orchestrator.list_agents()
                print(f"\nНайдено агентов: {len(agents)}")
                for agent in agents:
                    status = "🟢" if agent.get("status") == "running" else "🔴"
                    print(f"  {status} {agent.get('name')} ({agent.get('status')})")

            elif choice == "5":
                agent_name = input("Имя агента: ").strip()
                message = input("Сообщение: ").strip()
                response = orchestrator.process_input(message, agent_name)
                print(f"\nОтвет: {response}")

            elif choice == "6":
                message = input("Сообщение: ").strip()
                response = orchestrator.process_input(message)
                print(f"\nОтвет: {response}")

            elif choice == "7":
                memory = orchestrator.get_shared_memory()
                print(f"\nОбщая память:")
                print(json.dumps(memory, indent=2, ensure_ascii=False))

            elif choice == "8":
                print("\n Введите ваш запрос для анализа:")
                print("Пример: 'Создай приложение для управления задачами'")
                request = input("> ").strip()

                if not request:
                    print(" Запрос не может быть пустым")
                    continue

                try:
                    print("\n Анализирую запрос...")
                    plan = orchestrator.analyze_request(request)

                    parser = ResponseParser()
                    formatted = parser.format_plan(plan)
                    print(formatted)

                    save_to_file = input("\n Сохранить план в файл? (y/n): ").strip().lower()
                    if save_to_file == 'y':
                        filename = f"workspace/analysis_{plan.get('project_name', 'project').replace(' ', '_')}.json"
                        with open(filename, 'w', encoding='utf-8') as f:
                            json.dump(plan, f, indent=2, ensure_ascii=False)
                        print(f" План сохранен: {filename}")

                except Exception as e:
                    print(f" Ошибка анализа: {e}")
                    logger.error(f"Analysis error: {e}", exc_info=True)

            elif choice == "9":
                print("\n Завершение работы...")
                break

            else:
                print(" Неверный выбор")

    finally:
        orchestrator.shutdown()


if __name__ == "__main__":
    main()