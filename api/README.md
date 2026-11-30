# Renal COIL API · Proyecto Integrador (FastAPI)

Aplicación web en **FastAPI** para registrar señales de alerta renal en personas con diabetes y orientar cuándo consultar. Hace parte del proyecto COIL Renal (Universidad Católica de Colombia, Tecnológico de Monterrey y Universidad de Florida).

> Educativa: no diagnostica ni reemplaza la consulta médica.

**Curso:** Desarrollo de Software · **Profesor:** Sergio Iván Galvis Motoa · **Integrantes:** Mathew Pereira Uribe (67001217), Laura Valentina Vásquez Prieto (67001090), Gabriel Mauricio Betancourt Mesa (67001723).

## Cómo ejecutarlo

Python 3.11 o más reciente.

```bash
cd api
pip install -r requirements.txt
uvicorn app.main:app --reload     # http://127.0.0.1:8000  (documentación del API en /docs)
python -m pytest -q               # 33 pruebas
```

La primera vez crea la base de datos `data/renal.db` (SQLite) y carga datos iniciales desde `data/semilla/`. Para usar PostgreSQL basta definir `DATABASE_URL`.

## Estructura

```
api/
  app/
    main.py            aplicación, archivos estáticos y manejo de errores (HTML o JSON según el cliente)
    db.py              conexión a la base de datos (SQLModel)
    models.py          tablas Categoria, Senal, Revision, RevisionSenal y esquemas de validación
    servicios.py       reglas del negocio, imágenes, búsqueda y estadísticas
    dataset.py         dataset externo UCI Chronic Kidney Disease
    semilla.py         datos iniciales
    routers/api.py     API JSON (/api/...)
    routers/web.py     páginas HTML y formularios
    templates/         plantillas Jinja2
    static/            CSS, JS de validación, imágenes y subidas
  data/semilla/        CSV con datos iniciales coherentes
  data/externo/        kidney_disease.csv (400 pacientes)
  docs/diagramas/      diagramas (.mmd y .png)
  tests/               pruebas del API y de las páginas
  Dockerfile           imagen para desplegar
```

## Modelos y reglas del negocio

| Modelo | Relación | Reglas |
|---|---|---|
| **Categoria** | 1 categoría → N señales | Título único (409). No se elimina si tiene señales activas (409). |
| **Senal** | N señales → 1 categoría · N↔N revisiones | Id en minúsculas. Solo en una categoría activa (409). Se enriquece con el dataset externo. |
| **Revision** | N↔N señales (tabla `RevisionSenal`) | El servidor calcula el nivel: si hay una señal urgente gana **urgente**; si hay otras, **consulta**; si no, **ninguno**. Rechaza señales inactivas o inexistentes (422). |

Todos tienen **eliminación lógica** (`estado` activo/inactivo), **histórico** (`?estado=inactivo`) y **restaurar**. No se editan registros inactivos (409).

## Dataset externo

**Chronic Kidney Disease** · UCI Machine Learning Repository (Rubini, Soundarapandian y Eswaran, 2015) · DOI [10.24432/C5G020](https://doi.org/10.24432/C5G020) · licencia CC BY 4.0. Copia publicada en Kaggle (`mansoordaku/ckdisease`).

400 pacientes (250 con enfermedad renal crónica y 150 sin ella). Cada señal se relaciona con una variable del dataset y muestra en qué porcentaje de pacientes con y sin ERC aparece:

| Señal | Variable | Con ERC | Sin ERC |
|---|---|---|---|
| Orina con espuma | `al` (albúmina > 0) | 74.2 % | 0.0 % |
| Hinchazón | `pe` (edema) | 30.4 % | 0.0 % |
| Cansancio o palidez | `ane` (anemia) | 24.0 % | 0.0 % |
| Pérdida de apetito | `appet` = poor | 32.8 % | 0.0 % |
| Presión alta | `htn` | 58.8 % | 0.0 % |

## Endpoints

| Método | Ruta | Descripción | Respuestas |
|---|---|---|---|
| GET | `/api/categorias/` | Lista (filtros `estado`, `q`) | 200 |
| POST | `/api/categorias/` | Crear | 201, 409, 422 |
| GET | `/api/categorias/{id}` | Ver | 200, 404, 422 |
| PUT | `/api/categorias/{id}` | Editar | 200, 404, 409, 422 |
| DELETE | `/api/categorias/{id}` | Eliminar (lógico) | 200, 404, 409 |
| PATCH | `/api/categorias/{id}/restaurar` | Restaurar | 200, 404 |
| POST | `/api/categorias/{id}/imagen` | Subir imagen (PNG/JPG/WEBP ≤ 2 MB) | 200, 404, 422 |
| GET | `/api/senales/` | Lista (filtros `estado`, `q`, `categoria_id`, `urgente`) | 200 |
| POST | `/api/senales/` | Crear | 201, 409, 422 |
| GET · PUT · DELETE | `/api/senales/{id}` | Ver, editar, eliminar | 200, 404, 409, 422 |
| PATCH | `/api/senales/{id}/restaurar` | Restaurar | 200, 404, 409 |
| POST | `/api/senales/{id}/imagen` | Subir imagen | 200, 404, 422 |
| GET | `/api/revisiones/` | Lista (filtros `estado`, `nivel`, `q`) | 200 |
| POST | `/api/revisiones/` | Crear (calcula el nivel) | 201, 422 |
| GET · PUT · DELETE | `/api/revisiones/{id}` | Ver, editar, eliminar | 200, 404, 409, 422 |
| PATCH | `/api/revisiones/{id}/restaurar` | Restaurar | 200, 404 |
| GET | `/api/buscar?q=` | Búsqueda en los tres modelos | 200, 422 |
| GET | `/api/estadisticas` | Datos del dashboard | 200 |
| GET | `/api/dataset` | Resumen y comparación del dataset | 200 |

Páginas HTML: `/`, `/categorias`, `/senales`, `/revisiones` (con `nueva`, `{id}`, `{id}/editar`), `/dashboard`, `/buscar`, `/acerca`.

## Diagramas

Las fuentes están en `docs/diagramas/*.mmd` y las imágenes en `docs/diagramas/*.png`.

### Diagrama de clases
```mermaid
classDiagram
    direction LR
    class Categoria {
        +int id
        +str titulo
        +str descripcion
        +str imagen
        +Estado estado
    }
    class Senal {
        +str id
        +str texto
        +bool urgente
        +str variable_dataset
        +str imagen
        +Estado estado
        +int categoria_id
        +hallazgo() str
    }
    class Revision {
        +int id
        +datetime fecha
        +Nivel nivel
        +str mensaje
        +str nota
        +Estado estado
        +evaluar(senales)
    }
    class RevisionSenal {
        +int revision_id
        +str senal_id
    }
    class Estado {
        <<enumeration>>
        activo
        inactivo
    }
    class Nivel {
        <<enumeration>>
        ninguno
        consulta
        urgente
    }
    class DatasetUCI {
        <<servicio>>
        +resumen() dict
        +comparacion(variable) dict
        +hallazgo(variable) str
    }
    Categoria "1" --> "0..*" Senal : agrupa
    Revision "0..*" -- "0..*" Senal : marca
    RevisionSenal .. Revision
    RevisionSenal .. Senal
    Senal ..> DatasetUCI : se enriquece con
    Revision ..> Nivel
    Senal ..> Estado
```

### Modelo de datos
```mermaid
erDiagram
    CATEGORIA ||--o{ SENAL : "agrupa"
    SENAL ||--o{ REVISIONSENAL : "aparece en"
    REVISION ||--o{ REVISIONSENAL : "marca"
    CATEGORIA {
        int id PK
        varchar titulo UK
        varchar descripcion
        varchar imagen
        varchar estado
    }
    SENAL {
        varchar id PK
        varchar texto
        boolean urgente
        varchar variable_dataset
        varchar imagen
        varchar estado
        int categoria_id FK
    }
    REVISION {
        int id PK
        datetime fecha
        varchar nivel
        varchar mensaje
        varchar nota
        varchar estado
    }
    REVISIONSENAL {
        int revision_id PK, FK
        varchar senal_id PK, FK
    }
```

### Diagrama de actividades (nueva revisión)
```mermaid
flowchart TD
    A([Inicio]) --> B[La persona abre «Nueva revisión»]
    B --> C[Marca las señales y escribe una nota]
    C --> D{¿Validación en el navegador?}
    D -- No --> C
    D -- Sí --> E[POST /revisiones/nueva]
    E --> F{¿Señales existen y están activas?<br/>¿Nota ≤ 300 caracteres?}
    F -- No --> G[422: el formulario vuelve con el error] --> C
    F -- Sí --> H{¿Alguna señal es urgente?}
    H -- Sí --> I[Nivel urgente]
    H -- No --> J{¿Marcó alguna señal?}
    J -- Sí --> K[Nivel consulta]
    J -- No --> L[Nivel ninguno]
    I --> M[Guardar en la base de datos]
    K --> M
    L --> M
    M --> N[Mostrar orientación + hallazgos del dataset UCI]
    N --> O[Actualizar dashboard]
    O --> P([Fin])
```

### Diagrama de despliegue
```mermaid
flowchart LR
    Dev[Equipo<br/>git push] --> GH[(GitHub<br/>mpereira17-uc/renal-coil)]
    GH -- Actions --> CI[CI: eslint, vitest,<br/>pytest del API]
    GH -- push a main --> CF[Cloudflare Workers<br/>sitio educativo estático]
    GH -- Blueprint render.yaml --> RD[Render<br/>Python 3.12 + Uvicorn]
    RD --> APP[FastAPI<br/>HTML Jinja2 + API JSON]
    APP --> DB[(SQLite o PostgreSQL<br/>DATABASE_URL)]
    APP --> UP["/static/uploads<br/>imágenes"]
    APP --> DS[(Dataset UCI CKD<br/>kidney_disease.csv)]
    U[Navegador, celular,<br/>curl o Postman] --> CF
    U --> APP
```

### Mapa de endpoints
```mermaid
flowchart LR
    API((FastAPI)) --> C["/api/categorias"]
    API --> S["/api/senales"]
    API --> R["/api/revisiones"]
    API --> X["/api/buscar · /api/estadisticas · /api/dataset"]
    API --> W[Páginas HTML]
    C --> C1[GET lista · POST crear<br/>GET/PUT/DELETE id<br/>PATCH restaurar · POST imagen]
    S --> S1[GET lista con filtros<br/>POST crear · GET/PUT/DELETE id<br/>PATCH restaurar · POST imagen]
    R --> R1[GET lista por nivel<br/>POST crear · GET/PUT/DELETE id<br/>PATCH restaurar]
    W --> W1["/ · /categorias · /senales<br/>/revisiones · /dashboard · /buscar"]
```

## Despliegue

El archivo `render.yaml` (en la raíz del repositorio) crea el servicio en **Render**:

1. Entrar a [render.com](https://render.com) con la cuenta de GitHub.
2. **New › Blueprint** y elegir `mpereira17-uc/renal-coil`.
3. Render lee `render.yaml`, instala `api/requirements.txt` e inicia Uvicorn. La URL queda como `https://renal-coil-api.onrender.com`.

También se puede desplegar con Docker (`docker build -t renal-api api && docker run -p 8000:8000 renal-api`). El sitio educativo estático sigue publicado en https://renal-coil.renalcoil.workers.dev.

## Validación

- **Front:** atributos HTML (`required`, `minlength`, `maxlength`, `pattern`, `accept`) y `static/js/app.js`, que muestra el error junto al campo, revisa tipo y tamaño de la imagen y pide confirmación antes de eliminar.
- **Back:** esquemas pydantic/SQLModel (largos, tipos, id con formato, variable del dataset válida, limpieza de espacios), reglas del negocio con `HTTPException` (404, 409, 422), imagen validada por su contenido y no por el nombre, y un manejador global que responde 500 sin tumbar el servidor. Los errores salen en HTML para el navegador y en JSON para `/api`.
