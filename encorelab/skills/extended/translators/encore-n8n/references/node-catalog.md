# Catálogo de Nodos N8N y Mapeo a Python

Referencia rápida usada por `encore-n8n` para interpretar tipos de nodo y sugerir bibliotecas Python equivalentes. No es exhaustivo: cubre los nodos más comunes. Cuando el tipo del nodo no esté listado, dedúcelo por el nombre (`type` sigue el patrón `n8n-nodes-base.<servicio>` o `@n8n/n8n-nodes-langchain.<servicio>`) y por `parameters`.

## Convenciones

- **Tipo en el JSON**: campo `type` del nodo
- **Significado semántico**: lo que el nodo representa en términos de negocio
- **Python**: biblioteca recomendada y patrón de uso

---

## 1. Triggers (entrada del workflow)

| Tipo en el JSON | Significado | Python |
|---|---|---|
| `n8n-nodes-base.webhook` | Endpoint HTTP que dispara el flujo | FastAPI o Flask. Ruta POST/GET con `parameters.path` |
| `n8n-nodes-base.scheduleTrigger` | Disparo periódico (cron) | APScheduler (`BlockingScheduler`) o systemd timer |
| `n8n-nodes-base.cron` | Cron clásico (versiones antiguas) | APScheduler o crontab |
| `n8n-nodes-base.intervalTrigger` | Bucle de tiempo fijo | `while True: ... time.sleep(N)` o APScheduler |
| `n8n-nodes-base.manualTrigger` | Ejecución manual | Script CLI (Typer, argparse) |
| `n8n-nodes-base.emailReadImap` | Lectura de buzón IMAP | `imapclient` + `email` |
| `n8n-nodes-base.executeWorkflowTrigger` | Sub-workflow llamado por otro | Función Python invocable |
| `n8n-nodes-base.errorTrigger` | Disparo ante un error de otro workflow | Hook de excepción, decorator de error |

Triggers de servicios (patrón `<servicio>Trigger`): se mapean a webhooks o polling en el SDK del servicio (ej.: `slackTrigger` se vuelve un webhook de Slack o polling vía `slack-sdk`).

---

## 2. HTTP y APIs

| Tipo en el JSON | Significado | Python |
|---|---|---|
| `n8n-nodes-base.httpRequest` | Llamada HTTP genérica | `httpx` (recomendado, soporta sync y async) o `requests` |
| `n8n-nodes-base.respondToWebhook` | Respuesta a un webhook recibido | Return de la ruta FastAPI/Flask |
| `n8n-nodes-base.graphql` | Query GraphQL | `gql` o `httpx` directo |
| `n8n-nodes-base.webhook` (output) | Confirmación de webhook | Response de la ruta |

---

## 3. Lógica y flujo

| Tipo en el JSON | Significado | Python |
|---|---|---|
| `n8n-nodes-base.if` | Condicional binaria | `if/else` |
| `n8n-nodes-base.switch` | Multi-branch por valor | `match/case` (Python 3.10+) o `if/elif` |
| `n8n-nodes-base.merge` | Unión de ramas paralelas | Combinación de listas, `dict.update`, `pandas.concat` |
| `n8n-nodes-base.splitInBatches` | Procesamiento por lotes | `itertools.batched` (3.12+) o bucle manual |
| `n8n-nodes-base.itemLists` | Operaciones de lista (split, agregación) | List comprehension, `itertools` |
| `n8n-nodes-base.wait` | Espera entre pasos | `time.sleep(s)` o `await asyncio.sleep(s)` |
| `n8n-nodes-base.noOp` | Paso directo | `pass` o función identidad |
| `n8n-nodes-base.stopAndError` | Interrumpe con error | `raise Exception(...)` |
| `n8n-nodes-base.executeWorkflow` | Llama a otro workflow | Llamada a función/módulo Python |

---

## 4. Manipulación de datos

| Tipo en el JSON | Significado | Python |
|---|---|---|
| `n8n-nodes-base.set` | Define valores en campos | Asignación en dict |
| `n8n-nodes-base.editFields` | Edita la estructura del ítem | `dict.update`, list comp, dataclasses |
| `n8n-nodes-base.removeDuplicates` | Elimina duplicados | `set()`, `dict.fromkeys()`, `pandas.drop_duplicates` |
| `n8n-nodes-base.aggregate` | Agrupación y agregación | `itertools.groupby` o `pandas.groupby` |
| `n8n-nodes-base.dateTime` | Manipulación de fechas | `datetime`, `dateutil`, `arrow`, `pendulum` |
| `n8n-nodes-base.crypto` | Hash, criptografía | `hashlib`, `hmac`, `cryptography` |
| `n8n-nodes-base.compression` | Zip, gzip | `zipfile`, `gzip`, `tarfile` |
| `n8n-nodes-base.xml` | Parse/build XML | `xml.etree.ElementTree`, `lxml` |
| `n8n-nodes-base.html` | Parse HTML | `beautifulsoup4`, `lxml` |
| `n8n-nodes-base.markdown` | Conversión Markdown | `markdown`, `mistune` |
| `n8n-nodes-base.spreadsheetFile` | Lectura/escritura XLSX/CSV | `openpyxl`, `pandas`, `csv` |

---

## 5. Ejecución de código

| Tipo en el JSON | Significado | Python |
|---|---|---|
| `n8n-nodes-base.function` | Código JS arbitrario (legacy) | Función Python pura. Leer `parameters.functionCode` y describir la lógica |
| `n8n-nodes-base.functionItem` | JS aplicado por ítem | List comprehension o `map()` |
| `n8n-nodes-base.code` | Código JS o Python (versión nueva) | Función Python pura. Verificar `parameters.language` |

Al traducir nodos Function/Code para el `design.md`: describe la lógica en pseudocódigo, no copies el JS literal. El Python equivalente debe ser idiomático.

---

## 6. Bases de datos

| Tipo en el JSON | Significado | Python |
|---|---|---|
| `n8n-nodes-base.postgres` | Postgres | `psycopg[binary]` (v3) o `asyncpg` |
| `n8n-nodes-base.mysql` | MySQL/MariaDB | `pymysql` o `mysql-connector-python`, `aiomysql` |
| `n8n-nodes-base.mongoDb` | MongoDB | `pymongo` o `motor` (async) |
| `n8n-nodes-base.redis` | Redis | `redis-py` (soporta sync y async) |
| `n8n-nodes-base.supabase` | Supabase | `supabase-py` |
| `n8n-nodes-base.microsoftSql` | SQL Server | `pyodbc` o `pymssql` |
| `n8n-nodes-base.snowflake` | Snowflake | `snowflake-connector-python` |
| `n8n-nodes-base.questDb` | QuestDB | `psycopg` (compatible con PG wire) |

ORMs sugeridos cuando el workflow tenga muchas operaciones relacionales: `SQLAlchemy 2.x` o `SQLModel`.

---

## 7. Comunicación

| Tipo en el JSON | Significado | Python |
|---|---|---|
| `n8n-nodes-base.emailSend` | Envío de email SMTP | `smtplib` + `email`, `yagmail`, `aiosmtplib` |
| `n8n-nodes-base.gmail` | Gmail (API) | `google-api-python-client` |
| `n8n-nodes-base.slack` | Slack (mensajes, canales) | `slack-sdk` |
| `n8n-nodes-base.discord` | Discord | `discord.py` o webhook directo vía `httpx` |
| `n8n-nodes-base.telegram` | Telegram Bot | `python-telegram-bot` o `aiogram` |
| `n8n-nodes-base.whatsApp` | WhatsApp Business API | `httpx` directo (no hay un SDK oficial de Python maduro) |
| `n8n-nodes-base.twilio` | SMS/voz Twilio | SDK `twilio` |
| `n8n-nodes-base.sendGrid` | SendGrid | SDK `sendgrid` |
| `n8n-nodes-base.mailchimp` | Mailchimp | `mailchimp-marketing` |

---

## 8. IA y LLM

| Tipo en el JSON | Significado | Python |
|---|---|---|
| `n8n-nodes-base.openAi` o `@n8n/n8n-nodes-langchain.openAi` | OpenAI (chat, embeddings, imágenes) | SDK `openai` |
| `@n8n/n8n-nodes-langchain.lmChatAnthropic` | Anthropic Claude | SDK `anthropic` |
| `@n8n/n8n-nodes-langchain.lmChatGoogleGemini` | Google Gemini | `google-generativeai` |
| `@n8n/n8n-nodes-langchain.embeddingsOpenAi` | Embeddings | SDK `openai` |
| `@n8n/n8n-nodes-langchain.vectorStorePinecone` | Pinecone | `pinecone-client` |
| `@n8n/n8n-nodes-langchain.vectorStoreSupabase` | Supabase pgvector | `supabase-py` + `pgvector` |
| `@n8n/n8n-nodes-langchain.vectorStoreQdrant` | Qdrant | `qdrant-client` |
| `@n8n/n8n-nodes-langchain.agent` | Agent LangChain | `langchain` o `langgraph` |
| `@n8n/n8n-nodes-langchain.chainLlm` | Chain básica | Llamada directa al SDK del LLM |
| `n8n-nodes-base.huggingFace` | Hugging Face | `transformers`, `huggingface_hub` |

Para proyectos nuevos, considera si LangChain/LangGraph es necesario o si una llamada directa al SDK del LLM es más simple.

---

## 9. Archivos y almacenamiento en la nube

| Tipo en el JSON | Significado | Python |
|---|---|---|
| `n8n-nodes-base.readBinaryFile` | Lectura de archivo local | `open(path, 'rb')` |
| `n8n-nodes-base.writeBinaryFile` | Escritura de archivo local | `open(path, 'wb')` |
| `n8n-nodes-base.s3` | AWS S3 | `boto3` |
| `n8n-nodes-base.googleDrive` | Google Drive | `google-api-python-client` + `google-auth` |
| `n8n-nodes-base.googleCloudStorage` | GCS | `google-cloud-storage` |
| `n8n-nodes-base.dropbox` | Dropbox | SDK `dropbox` |
| `n8n-nodes-base.ftp` | FTP/SFTP | `ftplib` o `paramiko` |
| `n8n-nodes-base.ssh` | SSH | `paramiko` o `fabric` |
| `n8n-nodes-base.box` | Box | `boxsdk` |

---

## 10. Productividad y SaaS

| Tipo en el JSON | Significado | Python |
|---|---|---|
| `n8n-nodes-base.googleSheets` | Google Sheets | `gspread` o `google-api-python-client` |
| `n8n-nodes-base.googleCalendar` | Google Calendar | `google-api-python-client` |
| `n8n-nodes-base.googleDocs` | Google Docs | `google-api-python-client` |
| `n8n-nodes-base.airtable` | Airtable | `pyairtable` |
| `n8n-nodes-base.notion` | Notion | `notion-client` |
| `n8n-nodes-base.trello` | Trello | `py-trello` o `httpx` directo |
| `n8n-nodes-base.asana` | Asana | SDK `asana` |
| `n8n-nodes-base.jira` | Jira | SDK `jira` o `atlassian-python-api` |
| `n8n-nodes-base.gitHub` | GitHub | `PyGithub` o `httpx` directo |
| `n8n-nodes-base.gitLab` | GitLab | `python-gitlab` |
| `n8n-nodes-base.hubspot` | HubSpot | `hubspot-api-client` |
| `n8n-nodes-base.salesforce` | Salesforce | `simple-salesforce` |
| `n8n-nodes-base.shopify` | Shopify | `ShopifyAPI` |
| `n8n-nodes-base.stripe` | Stripe | SDK `stripe` |

---

## 11. Credenciales y autenticación

Mapeo de tipos de credencial de N8N a patrones de Python:

| Tipo de credencial N8N | Significado | Patrón Python |
|---|---|---|
| `httpHeaderAuth` | Header personalizado (generalmente API key) | Variable de entorno, header en todas las llamadas |
| `httpBasicAuth` | Basic Auth | Tupla `(user, pass)` en `httpx`, tomadas de variables de entorno |
| `httpQueryAuth` | API key en el querystring | Param fijo en todas las llamadas |
| `oAuth2Api` | OAuth2 (con refresh) | `authlib` o `requests-oauthlib`, persistir el refresh token |
| `oAuth1Api` | OAuth1 | `requests-oauthlib` |
| `<servicio>Api` (ej.: `slackApi`, `googleApi`) | Credencial específica del servicio | Seguir el SDK oficial del servicio |

Recomendación general: nunca hardcodear. Usar `pydantic-settings` o `python-dotenv` para leer desde `.env`. Para producción, usar un secret manager (AWS Secrets Manager, HashiCorp Vault, etc.).

---

## 12. Patrones arquitectónicos sugeridos

Según el trigger principal:

| Trigger | Arquitectura Python recomendada |
|---|---|
| Webhook | FastAPI (asíncrono, validación con Pydantic) |
| Schedule/Cron | Script standalone con APScheduler o systemd timer |
| Manual | CLI con Typer o argparse |
| Email IMAP | Worker daemon con bucle de polling |
| Trigger de SaaS (polling) | Worker asíncrono con asyncio |
| Multi-trigger | FastAPI con endpoints + APScheduler embebido |

Consideraciones adicionales:

- Workflow con muchas llamadas HTTP en paralelo: usar `asyncio` + `httpx.AsyncClient`
- Workflow con batches largos: usar Celery, RQ o Dramatiq
- Workflow con estado entre ejecuciones: persistir en Postgres/Redis (no en memoria)
- Workflow crítico: agregar observabilidad desde el inicio (`structlog`, OpenTelemetry)

---

## 13. Manejo de errores y retries

Comportamientos comunes en N8N y su equivalente en Python:

| Comportamiento N8N | Python |
|---|---|
| `continueOnFail` en el nodo | `try/except` que registra y sigue |
| `retryOnFail` con intentos | `tenacity` (decorator `@retry`) |
| `errorTrigger` (workflow de error) | Handler global de excepción, alerta vía Slack/email |
| Timeout en HTTP request | `httpx.Timeout(...)` explícito |
| Wait entre retries | Backoff exponencial vía `tenacity` |

---

## 14. Observabilidad

Cuando el workflow tiene muchos pasos o es crítico, sugerir en el `design.md`:

- Logs estructurados (`structlog` o `loguru`)
- Tracing distribuido (`opentelemetry-api` + exporter)
- Métricas (`prometheus-client`)
- Endpoint de health check (FastAPI)
- Sentry para la captura de errores

---

## Notas finales

- Este catálogo cubre los nodos más comunes. Si aparece un tipo desconocido, registrarlo como 🟡 AL OJÍMETRO en la spec y pedir una aclaración al usuario.
- Las versiones de los nodos (`typeVersion`) pueden cambiar parámetros internos. Verificar si la estructura de `parameters` coincide con la versión.
- Los nodos de la comunidad (que empiezan con `n8n-nodes-<comunidad>`) pueden no tener un equivalente directo en Python. Tratar caso por caso.
