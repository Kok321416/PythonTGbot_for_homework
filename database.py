import sqlite3
import os
from datetime import datetime
from typing import List, Optional, Tuple
import json

class Database:
    def __init__(self, db_path: str = "bot_database.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Инициализация базы данных и создание таблиц"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Создание таблицы групп
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Создание таблицы домашних заданий
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS homework (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_type TEXT NOT NULL,
                file_name TEXT,
                comment TEXT,
                uploaded_by TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (group_id) REFERENCES groups (id)
            )
        ''')
        
        # Добавляем поле file_name если его нет
        try:
            cursor.execute("ALTER TABLE homework ADD COLUMN file_name TEXT")
        except sqlite3.OperationalError:
            # Поле уже существует
            pass
        
        # Добавляем поле comment если его нет
        try:
            cursor.execute("ALTER TABLE homework ADD COLUMN comment TEXT")
        except sqlite3.OperationalError:
            # Поле уже существует
            pass
        
        # Создание таблицы админов
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS admins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                user_id INTEGER UNIQUE NOT NULL,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def add_admin(self, username: str, user_id: int) -> bool:
        """Добавление админа"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR IGNORE INTO admins (username, user_id) VALUES (?, ?)",
                (username, user_id)
            )
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Ошибка добавления админа: {e}")
            return False
    
    def is_admin(self, user_id: int) -> bool:
        """Проверка, является ли пользователь админом"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM admins WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        conn.close()
        return result is not None
    
    def add_group(self, name: str, description: str = "") -> bool:
        """Добавление новой группы"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO groups (name, description) VALUES (?, ?)",
                (name, description)
            )
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Ошибка добавления группы: {e}")
            return False
    
    def get_all_groups(self) -> List[Tuple[int, str, str]]:
        """Получение всех групп"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, description FROM groups ORDER BY name")
        groups = cursor.fetchall()
        conn.close()
        return groups
    
    def delete_group(self, group_id: int) -> bool:
        """Удаление группы"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("DELETE FROM groups WHERE id = ?", (group_id,))
            cursor.execute("DELETE FROM homework WHERE group_id = ?", (group_id,))
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Ошибка удаления группы: {e}")
            return False
    
    def update_group(self, group_id: int, name: str, description: str = "") -> bool:
        """Обновление группы"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE groups SET name = ?, description = ? WHERE id = ?",
                (name, description, group_id)
            )
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Ошибка обновления группы: {e}")
            return False
    
    def add_homework(self, group_id: int, date: str, file_path: str, file_type: str, uploaded_by: str, file_name: str = None, comment: str = None) -> bool:
        """Добавление домашнего задания"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Если название файла не указано, берем из пути
            if not file_name:
                file_name = os.path.basename(file_path)
            
            cursor.execute(
                "INSERT INTO homework (group_id, date, file_path, file_type, uploaded_by, file_name, comment) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (group_id, date, file_path, file_type, uploaded_by, file_name, comment)
            )
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Ошибка добавления домашнего задания: {e}")
            return False
    
    def get_homework_by_group_and_date(self, group_id: int, date: str) -> Optional[Tuple[int, str, str, str, str, str, str]]:
        """Получение домашнего задания по группе и дате"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, file_path, file_type, uploaded_by, created_at, file_name, comment FROM homework WHERE group_id = ? AND date = ?",
            (group_id, date)
        )
        result = cursor.fetchone()
        conn.close()
        return result
    
    def get_available_dates_for_group(self, group_id: int) -> List[str]:
        """Получение доступных дат для группы"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT DISTINCT date FROM homework WHERE group_id = ? ORDER BY date DESC",
            (group_id,)
        )
        dates = [row[0] for row in cursor.fetchall()]
        conn.close()
        return dates
    
    def get_homework_list_for_group(self, group_id: int) -> List[Tuple[str, str, str, str, str]]:
        """Получение списка домашних заданий для группы (дата, название файла, тип, загружено кем, комментарий)"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT date, file_name, file_type, uploaded_by, comment FROM homework WHERE group_id = ? ORDER BY date DESC",
            (group_id,)
        )
        homework_list = cursor.fetchall()
        conn.close()
        return homework_list
    
    def get_homework_list_for_group_with_id(self, group_id: int) -> List[Tuple[int, str, str, str, str, str]]:
        """Получение списка домашних заданий для группы с ID (id, дата, название файла, тип, загружено кем, комментарий)"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, date, file_name, file_type, uploaded_by, comment FROM homework WHERE group_id = ? ORDER BY date DESC",
            (group_id,)
        )
        homework_list = cursor.fetchall()
        conn.close()
        return homework_list
    
    def delete_homework(self, homework_id: int) -> bool:
        """Удаление домашнего задания по ID"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Сначала получаем информацию о файле для удаления
            cursor.execute("SELECT file_path FROM homework WHERE id = ?", (homework_id,))
            result = cursor.fetchone()
            
            if not result:
                conn.close()
                return False
            
            file_path = result[0]
            
            # Удаляем запись из базы данных
            cursor.execute("DELETE FROM homework WHERE id = ?", (homework_id,))
            conn.commit()
            conn.close()
            
            # Удаляем файл с диска
            if os.path.exists(file_path):
                os.remove(file_path)
            
            return True
        except Exception as e:
            print(f"Ошибка удаления домашнего задания: {e}")
            return False
    
    def get_homework_by_id(self, homework_id: int) -> Optional[Tuple[int, int, str, str, str, str, str, str]]:
        """Получение домашнего задания по ID"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, group_id, date, file_path, file_type, uploaded_by, file_name, comment FROM homework WHERE id = ?",
            (homework_id,)
        )
        result = cursor.fetchone()
        conn.close()
        return result
    
    def delete_all_homework_for_group(self, group_id: int) -> Tuple[int, List[str]]:
        """Удаление всех домашних заданий для группы. Возвращает (количество удаленных, список файлов)"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Получаем все файлы для удаления
            cursor.execute("SELECT file_path FROM homework WHERE group_id = ?", (group_id,))
            file_paths = [row[0] for row in cursor.fetchall()]
            
            # Удаляем записи из базы данных
            cursor.execute("DELETE FROM homework WHERE group_id = ?", (group_id,))
            deleted_count = cursor.rowcount
            conn.commit()
            conn.close()
            
            # Удаляем файлы с диска
            for file_path in file_paths:
                if os.path.exists(file_path):
                    os.remove(file_path)
            
            return deleted_count, file_paths
        except Exception as e:
            print(f"Ошибка удаления всех домашних заданий для группы {group_id}: {e}")
            return 0, []
    
    def delete_homework_by_period(self, group_id: int, start_date: str, end_date: str) -> Tuple[int, List[str]]:
        """Удаление домашних заданий за период. Возвращает (количество удаленных, список файлов)"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Получаем все файлы для удаления в указанном периоде
            cursor.execute(
                "SELECT file_path FROM homework WHERE group_id = ? AND date >= ? AND date <= ?",
                (group_id, start_date, end_date)
            )
            file_paths = [row[0] for row in cursor.fetchall()]
            
            # Удаляем записи из базы данных
            cursor.execute(
                "DELETE FROM homework WHERE group_id = ? AND date >= ? AND date <= ?",
                (group_id, start_date, end_date)
            )
            deleted_count = cursor.rowcount
            conn.commit()
            conn.close()
            
            # Удаляем файлы с диска
            for file_path in file_paths:
                if os.path.exists(file_path):
                    os.remove(file_path)
            
            return deleted_count, file_paths
        except Exception as e:
            print(f"Ошибка удаления домашних заданий за период {start_date}-{end_date} для группы {group_id}: {e}")
            return 0, []
    
    def delete_all_homework(self) -> Tuple[int, List[str]]:
        """Удаление всех домашних заданий. Возвращает (количество удаленных, список файлов)"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Получаем все файлы для удаления
            cursor.execute("SELECT file_path FROM homework")
            file_paths = [row[0] for row in cursor.fetchall()]
            
            # Удаляем записи из базы данных
            cursor.execute("DELETE FROM homework")
            deleted_count = cursor.rowcount
            conn.commit()
            conn.close()
            
            # Удаляем файлы с диска
            for file_path in file_paths:
                if os.path.exists(file_path):
                    os.remove(file_path)
            
            return deleted_count, file_paths
        except Exception as e:
            print(f"Ошибка удаления всех домашних заданий: {e}")
            return 0, []


