# Статус развертывания Zenon Attendance

## ✅ Система развернута на локальном сервере

**Локальный сервер:** `192.168.11.148`  
**Прокси-сервер:** `77.42.94.216`

### Статус сервисов (на локальном сервере)

✅ **Backend:** активен на порту `8001`  
✅ **Frontend:** активен на порту `5173`  
✅ **База данных:** SQLite инициализирована  
✅ **Admin пользователь:** `admin / admin123` ⚠️ **СМЕНИТЬ ПАРОЛЬ!**

### Прямой доступ (внутренняя сеть)

- Frontend: `http://192.168.11.148:5173`
- Backend API: `http://192.168.11.148:8001/api/v1`
- API Docs: `http://192.168.11.148:8001/docs`
- Health: `http://192.168.11.148:8001/health`

### Через прокси (публичный доступ)

**⚠️ Требуется настройка nginx на прокси-сервере!**

См. инструкцию: `docs/AI/NGINX_PROXY_SETUP.md`

После настройки будет доступно:
- Frontend: `http://77.42.94.216/`
- API: `http://77.42.94.216/api/v1/`
- Docs: `http://77.42.94.216/docs`

### Управление сервисами

```bash
# Через туннель (порт 22001 = туннель к локальному серверу)
ssh -p 22001 root@77.42.94.216

# Или напрямую (если есть доступ)
ssh root@192.168.11.148

# Команды управления:
systemctl status zenon-backend zenon-frontend
systemctl restart zenon-backend zenon-frontend
systemctl stop zenon-backend zenon-frontend
```

### Файлы на сервере

- Backend: `/opt/zenon-attendance/backend`
- Frontend: `/opt/zenon-attendance/frontend`
- Database: `/opt/zenon-attendance/backend/hr_attendance.db`
- Storage: `/opt/zenon-attendance/_storage`
- Логи: `/opt/zenon-attendance/backend/backend.log`

### Следующие шаги

1. ⚠️ **Сменить пароль администратора** после первого входа
2. 📝 Настроить nginx на прокси-сервере (см. `docs/AI/NGINX_PROXY_SETUP.md`)
3. 🔒 Настроить SSL/HTTPS для безопасного доступа
4. 📊 Импортировать данные сотрудников (если нужно)
