import json
import logging
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

import requests

log_dir = Path("logs")
log_dir.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_dir / "orchestrator.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)


class SharedMemory:
    """Общая память для агентов"""

    def __init__(self):
        self.data: Dict[str, Any] = {}
        self.history: List[Dict] = []
        self.lock = threading.Lock()

    def set(self, key: str, value: Any):
        with self.lock:
            self.data[key] = value
            self.history.append({
                'timestamp': datetime.now().isoformat(),
                'action': 'set',
                'key': key,
                'value': str(value)
            })

    def get(self, key: str, default=None) -> Any:
        with self.lock:
            return self.data.get(key, default)

    def append_to_history(self, message: Dict):
        with self.lock:
            self.history.append({
                'timestamp': datetime.now().isoformat(),
                **message
            })

    def get_history(self) -> List[Dict]:
        with self.lock:
            return self.history.copy()

    def clear(self):
        with self.lock:
            self.data.clear()


class OllamaClient:
    """Клиент для работы с Ollama через REST API"""

    def __init__(self, base_url: str = "http://localhost:11434"):
        self.base_url = base_url
        self.logger = logging.getLogger("OllamaClient")

    def is_available(self) -> bool:
        """Проверка доступности Ollama"""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            return response.status_code == 200
        except:
            return False

    def generate(self, model: str, prompt: str, stream: bool = False) -> str:
        """Генерация ответа через Ollama"""
        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": model,
                    "prompt": prompt,
                    "stream": stream
                },
                timeout=60
            )
            response.raise_for_status()
            return response.json().get("response", "")
        except Exception as e:
            self.logger.error(f"Error calling Ollama: {e}")
            return f"Error: {str(e)}"

    def list_models(self) -> List[str]:
        """Получить список доступных моделей"""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=10)
            if response.status_code == 200:
                models = response.json().get("models", [])
                return [m["name"] for m in models]
        except Exception as e:
            self.logger.error(f"Error listing models: {e}")
        return []


class FakeLLMClient:
    """Эмулятор LLM для студенческих ПК"""

    def __init__(self):
        self.logger = logging.getLogger("FakeLLMClient")
        self.logger.info("FakeLLM initialized (emulation mode)")

    def is_available(self) -> bool:
        return True

    def generate(self, model: str, prompt: str, stream: bool = False) -> str:
        """Эмуляция генерации ответа"""
        self.logger.info(f"FakeLLM processing: {prompt[:50]}...")
        time.sleep(1)

        prompt_lower = prompt.lower()
        if "привет" in prompt_lower or "hello" in prompt_lower:
            return "Привет! Я эмулятор ИИ. Ожидается ответ на ваш запрос."
        elif "как дела" in prompt_lower:
            return "У меня всё отлично! Я готов к работе."
        elif "кто ты" in prompt_lower:
            return "Я FakeLLM - эмулятор языковой модели для тестирования."
        else:
            return f"Получен запрос: '{prompt}'. Это эмуляция ответа."

    def list_models(self) -> List[str]:
        return ["fake-llm-v1", "fake-llm-lite"]


class Orchestrator:
    """Оркестратор для управления ИИ агентами"""

    def __init__(self, workspace_path: str = "workspace", use_fake_llm: bool = False):
        self.logger = logging.getLogger("Orchestrator")
        self.workspace_path = Path(workspace_path)
        self.workspace_path.mkdir(parents=True, exist_ok=True)

        if use_fake_llm:
            self.llm_client = FakeLLMClient()
            self.logger.info("Using FakeLLM (emulation mode)")
        else:
            self.llm_client = OllamaClient()
            if self.llm_client.is_available():
                self.logger.info("Ollama is available")
            else:
                self.logger.warning("Ollama not available, falling back to FakeLLM")
                self.llm_client = FakeLLMClient()

        # Общая память
        self.shared_memory = SharedMemory()

        from agents.analyst import AnalystAgent
        self.analyst = AnalystAgent(
            llm_api_url="http://localhost:11434",
            use_fake_llm=use_fake_llm
        )
        self.logger.info("AnalystAgent initialized")

        self.agents: Dict[str, subprocess.Popen] = {}
        self.agent_processes: List[subprocess.Popen] = []

        self.logger.info("Orchestrator initialized")

    def register_agent(self, agent_name: str, agent_script: str):
        """Зарегистрировать агента"""
        agent_path = self.workspace_path / "agents" / agent_name
        agent_path.mkdir(parents=True, exist_ok=True)

        config = {
            "name": agent_name,
            "script": agent_script,
            "created_at": datetime.now().isoformat(),
            "status": "registered"
        }

        config_path = agent_path / "config.json"
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)

        self.logger.info(f"Agent '{agent_name}' registered")
        return config

    def launch_agent(self, agent_name: str) -> bool:
        """Запустить агента как подпроцесс"""
        agent_path = self.workspace_path / "agents" / agent_name
        config_path = agent_path / "config.json"

        if not config_path.exists():
            self.logger.error(f"Agent '{agent_name}' not found")
            return False

        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)

        script_path = Path(config["script"])
        if not script_path.exists():
            self.logger.error(f"Script '{script_path}' not found")
            return False

        try:
            process = subprocess.Popen(
                ["python", str(script_path)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1
            )

            self.agents[agent_name] = process
            self.agent_processes.append(process)

            config["status"] = "running"
            config["pid"] = process.pid
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)

            self.shared_memory.set(f"agent.{agent_name}.status", "running")
            self.logger.info(f"Agent '{agent_name}' launched (PID: {process.pid})")
            return True

        except Exception as e:
            self.logger.error(f"Failed to launch agent '{agent_name}': {e}")
            return False

    def stop_agent(self, agent_name: str) -> bool:
        """Остановить агента"""
        if agent_name not in self.agents:
            self.logger.warning(f"Agent '{agent_name}' not running")
            return False

        process = self.agents[agent_name]
        process.terminate()

        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()

        del self.agents[agent_name]

        agent_path = self.workspace_path / "agents" / agent_name
        config_path = agent_path / "config.json"
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            config["status"] = "stopped"
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)

        self.shared_memory.set(f"agent.{agent_name}.status", "stopped")
        self.logger.info(f"Agent '{agent_name}' stopped")
        return True

    def analyze_request(self, user_request: str) -> Dict:
        """
        Анализ запроса через AnalystAgent

        Args:
            user_request: Запрос пользователя

        Returns:
            Словарь с планом проекта
        """
        self.logger.info(f"Analyzing request via AnalystAgent: {user_request[:50]}...")

        try:
            plan = self.analyst.analyze(user_request)

            self.shared_memory.set("last_analysis", {
                "request": user_request,
                "plan": plan,
                "timestamp": datetime.now().isoformat()
            })

            print(f"\n Анализ завершен!")
            print(f" Проект: {plan.get('project_name', 'Unknown')}")
            print(f" Оценка: {plan.get('timeline', {}).get('estimated_days', 'N/A')} дней")

            return plan

        except Exception as e:
            self.logger.error(f"Analysis failed: {e}")
            raise

    def process_input(self, user_input: str, agent_name: Optional[str] = None) -> str:
        """Обработать ввод пользователя"""
        self.logger.info(f"Processing input: {user_input[:50]}...")

        self.shared_memory.append_to_history({
            "type": "user_input",
            "content": user_input
        })

        if agent_name and agent_name in self.agents:
            process = self.agents[agent_name]
            try:
                process.stdin.write(user_input + "\n")
                process.stdin.flush()
                response = process.stdout.readline()

                self.shared_memory.append_to_history({
                    "type": "agent_response",
                    "agent": agent_name,
                    "content": response
                })

                return response.strip()
            except Exception as e:
                self.logger.error(f"Error communicating with agent: {e}")
                return f"Error: {str(e)}"

        response = self.llm_client.generate("fake-llm-v1", user_input)

        self.shared_memory.append_to_history({
            "type": "llm_response",
            "content": response
        })

        return response

    def get_agent_status(self, agent_name: str) -> Dict:
        """Получить статус агента"""
        agent_path = self.workspace_path / "agents" / agent_name
        config_path = agent_path / "config.json"

        if not config_path.exists():
            return {"status": "not_found"}

        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)

        if agent_name in self.agents:
            config["status"] = "running"
            config["pid"] = self.agents[agent_name].pid

        return config

    def list_agents(self) -> List[Dict]:
        """Получить список всех агентов"""
        agents_dir = self.workspace_path / "agents"
        if not agents_dir.exists():
            return []

        agents = []
        for agent_folder in agents_dir.iterdir():
            if agent_folder.is_dir():
                config_path = agent_folder / "config.json"
                if config_path.exists():
                    with open(config_path, 'r', encoding='utf-8') as f:
                        config = json.load(f)
                    agents.append(config)

        return agents

    def get_shared_memory(self) -> Dict:
        """Получить общую память"""
        return {
            "data": self.shared_memory.data,
            "history": self.shared_memory.get_history()
        }

    def shutdown(self):
        """Остановить всех агентов"""
        self.logger.info("Shutting down orchestrator...")

        for agent_name in list(self.agents.keys()):
            self.stop_agent(agent_name)

        self.logger.info("Orchestrator shutdown complete")