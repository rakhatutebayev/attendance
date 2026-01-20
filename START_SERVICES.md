# 🚀 Запуск сервисов

## ✅ Статус запуска

Сервисы запущены!

### Backend API Server
- **URL**: http://localhost:8000
- **API Docs**: http://localhost:8000/api/docs
- **Health Check**: http://localhost:8000/health
- **Status**: ✅ Работает

### Frontend Development Server
- **URL**: http://localhost:5173 (или другой порт, если 5173 занят)
- **Status**: ✅ Запускается

---

## 📋 Команды для управления

### Остановить сервисы

**Backend:**
```bash
# Найти процесс и остановить
lsof -ti:8000 | xargs kill -9
# или
pkill -f "uvicorn app.main:app"
```

**Frontend:**
```bash
# Найти процесс и остановить
lsof -ti:5173 | xargs kill -9
# или
pkill -f "vite"
```

### Перезапустить сервисы

**Backend:**
```bash
cd backend
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

**Frontend:**
```bash
cd frontend
npm run dev
```

---

## 🔧 Настройка

### Backend
- Конфигурация: `backend/app/core/config.py`
- Переменные окружения: можно установить через `.env` файл
- База данных: PostgreSQL (по умолчанию `postgresql://hrapp:hrapp@localhost:5432/hr_attendance`)

### Frontend
- API URL: установлен в `.env` как `VITE_API_BASE_URL=http://localhost:8000/api/v1`
- Порт: Vite автоматически выбирает свободный порт (обычно 5173)

---

## ⚠️ Важные заметки

1. **База данных**: Убедитесь, что PostgreSQL запущен и доступен, иначе некоторые endpoints не будут работать
2. **Redis**: Опционально, нужен только для Celery (фоновые задачи)
3. **Storage Path**: По умолчанию `/data/hr_storage` - убедитесь, что директория существует и доступна для записи

---

## 📝 Следующие шаги

1. **Откройте браузер**: http://localhost:5173
2. **Войдите**: username: `admin`, password: `admin123` (если база инициализирована)
3. **Или инициализируйте базу**:
   ```bash
   cd backend
   alembic upgrade head
   python scripts/init_roles.py
   ```

---

**Система готова к работе!** 🎉
