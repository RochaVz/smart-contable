# SmartContable — Blueprint de clonación y evolución

> **Propósito:** describir el estado observable del repositorio y ofrecer una guía técnica para reconstruirlo o evolucionarlo hacia una aplicación de registros contables capturados manualmente. El documento distingue la implementación comprobada de las propuestas para la nueva versión.
>
> **Alcance de la inspección:** código fuente de `backend/app`, `backend/tests`, `frontend/src`, configuraciones, migraciones y documentación de despliegue. Se excluyeron ambientes virtuales, dependencias instaladas, cachés, archivos `.env` locales, registros y respaldos de datos. No se deben tratar los documentos históricos ni el README como garantía de que una característica esté plenamente integrada.

## 1. Resumen ejecutivo

### Objetivo y problema de negocio

SmartContable es una aplicación web SaaS en desarrollo para apoyar procesos contables y fiscales de empresas mexicanas. Su implementación actual automatiza el alta y procesamiento de CFDI, clasificación de cuentas, generación de pólizas, conciliación bancaria y vistas de información fiscal/financiera. Busca reducir captura y clasificación manual, consolidar información por empresa y facilitar el trabajo de contadores y responsables de negocio.

El núcleo actual de ingestión está centrado en CFDI/XML: a partir de los datos fiscales del XML se guardan facturas y complementos, y se alimentan ciertos cálculos, reportes y pólizas. También existe ingestión de estados de cuenta (principalmente PDF y CSV, con una ruta XML adicional) y algunas operaciones fiscales que ya aceptan origen manual. Por ello, eliminar XML no es solo retirar una pantalla de carga: requiere sustituir la fuente de datos de facturación y revisar cada cálculo y reporte dependiente de ella.

### Usuarios objetivo observables

- Contadores y auxiliares que administran registros de clientes y pólizas.
- Auditores que consultan información contable/fiscal.
- Propietarios o responsables de empresas que revisan indicadores e informes.
- Administradores de la aplicación.
- El modelo de usuario define los roles `admin`, `contador`, `auditor`, `auxiliar` y `cliente`; la política de permisos debe verificarse por endpoint antes de ampliar roles.

### Casos de uso principales actuales

1. Registrar usuarios, iniciar sesión y gestionar empresas.
2. Cargar CFDI individualmente o dentro de ZIP; validar la estructura, extraer atributos y conceptos, evitar duplicados, y persistir facturas/complementos.
3. Clasificar proveedores/conceptos con reglas por RFC, palabras o prefijos SAT.
4. Generar y consultar pólizas contables; editar asignaciones de conciliación.
5. Importar estados de cuenta PDF/CSV/XML, deduplicar cargas y movimientos, y relacionarlos con pólizas.
6. Consultar cálculos, periodos, declaraciones, DIOT, indicadores y reportes fiscales/financieros.
7. Configurar comisiones bancarias, hacer exportaciones y administrar respaldos locales del dispositivo.

### Entradas y salidas

| Entrada | Procesamiento | Salida |
|---|---|---|
| Credenciales de usuario | Validación, hash de contraseña, emisión/verificación JWT | Token bearer y perfil de usuario |
| Datos de empresa | Validación de esquema, RFC y propiedad del usuario | Empresa y configuración fiscal |
| XML CFDI o ZIP | Parseo SAT, validación de pertenencia y UUID, extracción de impuestos/conceptos y persistencia | Factura o complemento, resumen de carga, posibles pólizas |
| Estado de cuenta PDF/CSV/XML | Extracción de texto/filas, normalización, validación, hash y conciliación | Cargas, movimientos, asignaciones y reportes |
| Filtros de empresa/periodo | Consultas y cálculos fiscales/financieros | JSON, CSV o archivos de exportación |
| Respuestas JSON API | Almacenamiento selectivo de snapshots en IndexedDB | Respaldo/descarga local del dispositivo |

Para la nueva versión se propone cambiar el insumo principal por registros manuales con concepto, descripción, fecha, monto, categoría, tipo y empresa; Excel sería una vía de importación/exportación, no el modelo de dominio.

## 2. Arquitectura general

### Arquitectura actual

La aplicación es un monorepo con una SPA React/Vite y una API FastAPI. La API utiliza SQLAlchemy ORM, Pydantic para validación/serialización, JWT para autenticación, y MySQL como base prevista; el código de conexión también contempla SQLite. Se usa Alembic para migraciones.

El flujo lógico esperado es `UI → API → servicios → persistencia`, pero la separación no es uniforme: hay lógica de negocio en endpoints y los servicios consultan SQLAlchemy directamente. No existe una carpeta `repositories` en el código inspeccionado. Los routers y modelos están organizados por dominio, mientras que los servicios mezclan reglas y acceso a datos. La refactorización de la nueva versión es una oportunidad para introducir servicios y repositorios claros, sin replicar esa mezcla.

```mermaid
flowchart LR
  U[Usuario: navegador] --> UI[React SPA / Vite]
  UI -->|Axios, JSON o multipart, JWT| API[FastAPI /api/v1]
  API --> AUTH[Dependencias: JWT, usuario y permisos]
  API --> SVC[Servicios de dominio]
  API --> ORM[SQLAlchemy ORM]
  SVC --> ORM
  ORM --> DB[(MySQL o SQLite)]
  SVC --> OBJ[Almacenamiento opcional S3]
  SVC --> AI[OpenAI opcional: análisis de estado de cuenta]
  UI --> IDB[(IndexedDB: snapshots y respaldo local)]
  API --> OUT[JSON, CSV, ZIP / descargas]
```

### Capas y componentes

| Capa | Ubicación | Responsabilidad actual | Observaciones |
|---|---|---|---|
| Presentación | `frontend/src/pages`, `components`, `navigation` | Login, dashboard, vistas por empresa, carga de archivos, informes y módulos | `CompanyDetail.jsx` es un hub amplio; varios subcomponentes concentran vistas de dominio. |
| Cliente API | `frontend/src/services/api.js` | Cliente Axios, token bearer, tratamiento de 401 y snapshots | La URL base se configura con `VITE_API_URL`. |
| Respaldo cliente | `frontend/src/services/localBackup.js`, `backupCore.js` | IndexedDB, snapshots JSON y exportación/importación del paquete de respaldo | Es almacenamiento de respaldo/offline parcial, no sustituye la base del servidor. |
| Transporte/API | `backend/app/api/v1/endpoints` | Rutas, dependencias, validación HTTP y composición de servicios | Algunos handlers también contienen reglas, consultas y transacciones. |
| Seguridad/configuración | `backend/app/core` | JWT, dependencias, permisos, tenancy, settings, excepciones, logging y reglas SAT | Reutilizable con revisión de secretos, autorización y tenant scoping. |
| Dominio/persistencia | `backend/app/models`, `schemas` | Entidades SQLAlchemy y contratos Pydantic | Los esquemas no constituyen una capa de repositorio. |
| Servicios | `backend/app/services` | Parsing, cálculos, clasificación, pólizas, conciliación, exportación y persistencia | Buena parte combina lógica de dominio con consultas ORM. |
| IA | `backend/app/ai` | Análisis de estados de cuenta con OpenAI | Opcional y acoplado a entrada bancaria/documental. |
| Base de datos | SQLAlchemy + MySQL/SQLite | Persistencia relacional | Esquema administrado por Alembic; en desarrollo el lifespan puede llamar `create_all`. |
| Archivos | `backend/app/services/file_storage.py` | Almacenamiento opcional S3 y claves de objetos | Mantiene rutas/convenciones específicas para CFDI y estado de cuenta. |

## 3. Tecnologías utilizadas

### Backend

- **Lenguaje/runtime:** Python 3.13 (Dockerfile basado en `python:3.13-slim`).
- **API:** FastAPI, Starlette, Uvicorn, `python-multipart`, SlowAPI.
- **ORM/esquemas:** SQLAlchemy 2, Alembic, Pydantic 2 y `pydantic-settings`.
- **Base de datos:** PyMySQL para MySQL; soporte de SQLite en el engine. MySQL 8.4 se declara en `backend/docker-compose.yml`.
- **Autenticación/seguridad:** bcrypt, python-jose, cryptography; OAuth2 bearer/JWT.
- **CFDI/XML/SAT:** `defusedxml`, `lxml`, `xmltodict`, `cfdiclient`, `sat-ws`.
- **PDF/documentos:** PyMuPDF, pdfplumber/pdfminer.six, Pillow; el código también intenta usar PyPDF2 en un parser, aunque no aparece como dependencia declarada directa.
- **Excel/reportes:** openpyxl, ReportLab; en el parser legado hay soporte opcional de pandas.
- **IA/servicios:** OpenAI y httpx/requests; boto3 para S3.
- **Asincronía declarada:** Celery y Redis; `backend/app/tasks` no contiene tareas de negocio visibles en el inventario.
- **Pruebas:** pytest y pytest-asyncio.

### Frontend

- React 19, React DOM, React Router 7, Vite 8.
- Axios, Tailwind CSS 4, PostCSS, Lucide React, React Hot Toast, Recharts y JSZip.
- ESLint 10 y Playwright para lint y pruebas end-to-end.
- JavaScript/JSX; las pruebas unitarias de utilidad se ejecutan con Node test runner mediante `node --test`.
- PWA: manifest y service worker en `frontend/public`; configuración de rutas estáticas en `frontend/public/_redirects`/`vercel.json`.

### Infraestructura y herramientas

- Dockerfile y Docker Compose del backend; Docker Compose local integra MySQL.
- Alembic para cambios versionados del esquema.
- `render.yaml`, `infra/aws/smartcontable.yaml`, `.azure/deployment-plan.md` y configuraciones de Vercel documentan opciones distintas. No asumir que todas representan el despliegue vigente: README y plan Azure describen opciones/pilotos diferentes y el plan Azure declara que no hay aprovisionamiento ejecutado.
- Scripts de arranque Windows (`iniciar.bat`, `iniciar.ps1`) y utilidades en `scripts/`.
- Configuración de frontend y backend en sus respectivos `package.json`, `requirements.txt`, `vite.config.js`, `alembic.ini` y archivos de ejemplo.

### Dependencias críticas

FastAPI/Pydantic, SQLAlchemy, MySQL/SQLite, autenticación JWT y Alembic son necesarias para el servicio principal. El parser CFDI necesita las dependencias XML SAT; PDF requiere librerías de extracción; el almacenamiento de objetos requiere boto3 y credenciales/permisos AWS; las funciones IA requieren clave OpenAI. Para sustituir XML por captura manual se pueden retirar del runtime las bibliotecas CFDI/SAT/XML cuando ya no existan referencias ni archivos XML admitidos, pero no conviene quitar `lxml`/XML transitivamente sin verificar dependencias PDF/documentales restantes.

## 4. Estructura del proyecto

Árbol de directorios rastreados del proyecto (se omiten carpetas locales no versionadas, ambientes virtuales, cachés, dependencias instaladas, archivos secretos y dumps de datos):

```text
smart-contable/
├── .azure/                          # Plan y artefactos de preparación Azure
├── backend/
│   ├── alembic/versions/            # Historial versionado de esquema
│   ├── app/
│   │   ├── ai/                      # Agente de análisis de estado de cuenta
│   │   ├── api/v1/endpoints/         # Rutas de auth, admin, empresas, facturas, fiscal,
│   │   │                              # conciliación, pólizas, configuración y reportes
│   │   ├── core/                    # Settings, DB, auth, permisos, SAT, validators, logs
│   │   ├── models/                  # Entidades ORM y relaciones
│   │   ├── schemas/                 # Contratos Pydantic
│   │   ├── services/
│   │   │   └── bank_parser/         # Parsers/analyzer de estados de cuenta
│   │   ├── tasks/                   # Espacio de tareas, sin flujo de negocio visible
│   │   └── main.py                  # Aplicación FastAPI, lifespan, middleware y health
│   ├── tests/                       # Pruebas unitarias e integración backend
│   ├── Dockerfile, docker-compose*.yml
│   ├── requirements.txt, alembic.ini, pytest.ini
│   └── .env.example                 # Nombres y plantillas de configuración; no es secreto
├── docs/
│   └── tasks/                       # Documentación/artefactos de tareas
├── frontend/
│   ├── e2e/
│   │   └── helpers/                 # Fixtures, mocks y utilidades Playwright
│   ├── public/                      # Manifest, service worker, iconos y fallback de rutas
│   └── src/
│       ├── assets/
│       ├── components/              # Formularios, paneles, modales y UI compartida
│       │   ├── executive/           # Dashboard e informes ejecutivos
│       │   └── ui/
│       ├── hooks/                    # Datos/snapshots ejecutivos
│       ├── navigation/              # Hub de empresa y navegación ejecutiva
│       ├── pages/                    # Login, dashboard, empresa, admin, reportes
│       ├── services/                 # API, respaldo local, navegación y conciliación
│       └── utils/                    # Facturas, formatos, descargas y salud financiera
├── infra/
│   └── aws/                          # Plantilla AWS documentada
├── scripts/                         # Automatizaciones y utilidades
├── README.md                        # Descripción e instrucciones generales
└── documentos técnicos raíz         # Reportes de implementación/reorganización/hallazgos
```

### Archivos importantes y relación entre módulos

| Archivo o carpeta | Papel |
|---|---|
| `backend/app/main.py` | Construye FastAPI, registra modelos, middleware CORS y manejadores de excepción; monta el router en `/api/v1`, y expone `/`, `/health`, `/ready`. |
| `backend/app/api/v1/router.py` | Incluye los diez routers funcionales/versionados. |
| `backend/app/core/config.py`, `database.py` | Settings y engine/session SQLAlchemy. Configuración declara variables sensibles y de infraestructura. |
| `backend/app/core/dependencies.py`, `security.py`, `permissions.py` | Resolución de usuario actual, emisión/verificación JWT y autorización por rol/admin. |
| `backend/app/models/` | Usuario/empresa, facturas, pólizas, bancos, configuración contable, fiscal y complementos CFDI. |
| `backend/app/schemas/` | Contratos de autenticación, empresa, factura, fiscal, usuario, mapeo y comisión. |
| `backend/app/services/sat_parser.py` | Núcleo del mapeo XML CFDI → diccionario de datos normalizados. |
| `backend/app/services/cfdi_helpers.py` | Normalización de RFC/UUID, control duplicado, pertenencia, etiquetas y recuperación XML/S3. |
| `backend/app/api/v1/endpoints/facturas.py` | Ingesta XML/ZIP y coordinación de factura/complemento/póliza. |
| `backend/app/services/calculos_fiscales.py`, `fiscal_*.py`, `diot.py` | Cálculos, indicadores, diferencias y resultados fiscales. |
| `backend/app/services/polizas.py`, `clasificador.py`, `comisiones.py` | Generación de partidas/pólizas, selección de cuentas y comisiones. |
| `backend/app/services/conciliacion.py`, `estados_cuenta.py`, `bank_parser/` | Normalización, parsing, hash, validación y conciliación de movimientos bancarios. |
| `backend/alembic/` | Migraciones históricas que definen las tablas/índices. Deben conservarse en despliegues existentes. |
| `frontend/src/App.jsx` | Rutas, autenticación de interfaz y carga diferida de páginas. |
| `frontend/src/pages/CompanyDetail.jsx` | Hub por empresa, integra filtros, carga CFDI, pólizas, conciliación, paneles e informes. |
| `frontend/src/services/api.js` | Axios, cabecera bearer, redirección ante 401 y guardado best-effort de snapshots. |
| `frontend/src/services/localBackup.js`, `backupCore.js` | IndexedDB, cobertura, migración/validación del paquete de respaldo. |
| `frontend/src/components/FileUploadModal.jsx` | Flujo UI de carga de archivos (verificar para eliminar/transformar en captura manual). |

No hay repositorio SQLAlchemy independiente. Los endpoints y/o servicios construyen consultas y commits ORM; por tanto, un clon que requiera mantenibilidad debería introducir repositorios de forma incremental y no afirmar que la arquitectura actual ya los tiene.

## 5. Flujo de datos

### Autenticación y solicitudes API

1. El usuario envía credenciales a `/api/v1/auth/login`; el backend obtiene el usuario, valida bcrypt y firma JWT.
2. El cliente conserva el token en `localStorage` y lo envía en `Authorization: Bearer ...`.
3. `get_current_user` decodifica el token, busca un usuario activo y entrega el objeto a la ruta. Los handlers comprueban además propiedad de empresa o rol cuando aplica.
4. El endpoint valida el payload con Pydantic/Query y ejecuta servicio/ORM.
5. La API retorna JSON o una respuesta de descarga. Un 401 en Axios limpia el token y dirige a `/login`; respuestas JSON elegibles se guardan como snapshot en IndexedDB.

### Ingesta CFDI actual

```mermaid
sequenceDiagram
  actor Usuario
  participant UI as React / FileUploadModal
  participant API as POST /facturas/subir-xml o /subir-zip
  participant Val as Validaciones de carga y empresa
  participant Parser as parsear_xml_sat
  participant Svc as helpers/complementos/pólizas
  participant DB as SQLAlchemy + DB
  participant S3 as S3 opcional
  Usuario->>UI: Selecciona XML o ZIP
  UI->>API: multipart/form-data + empresa_id
  API->>Val: Tamaño, extensión y acceso a empresa
  Val->>Parser: XML con namespaces CFDI
  Parser-->>API: Dict normalizado: factura, impuestos, conceptos y complementos
  API->>Val: RFC de empresa, UUID y duplicados
  alt CFDI complementario tipo P
    API->>Svc: guardar_complemento_pago y documentos relacionados
  else Factura
    API->>DB: Crear Factura
    API->>Svc: Guardar nómina/clasificaciones y generar póliza si aplica
  end
  opt S3 activado
    API->>S3: Guardar archivo original y persistir clave
  end
  API-->>UI: Resultado por archivo: éxitos, duplicados, omitidos y errores
```

Reglas de transformación observadas: detecta CFDI 3.3/4.0 por atributo `Version`; resuelve campos emisor/receptor, conceptos, impuestos federales/locales, datos de nómina y pagos; convierte importes a `Decimal` en totales y a `float` en ciertos datos de concepto; clasifica comprobante por tipo. El UUID es normalizado en mayúsculas y sirve de clave de unicidad por empresa. La validación funcional de pertenencia exige RFC de la empresa como emisor o receptor.

La ruta ZIP valida el tamaño del archivo, el número de entradas XML permitido y el tamaño de cada XML; los elementos se procesan individualmente y la respuesta incluye conteos/errores por lote. Los límites configurados se describen en la sección 9; confirmar valores de despliegue en el entorno destino.

### Estado de cuenta y conciliación

1. El endpoint recibe empresa, archivo y parámetros opcionales de banco/periodo.
2. Se valida autorización y tamaño; se identifica PDF/CSV/XML. PDF puede pasar por extracción de texto y parser por banco/genérico, y puede usarse el analizador IA de OpenAI configurado.
3. Se normalizan fecha, descripción, referencia, cargo/abono y saldo; se validan RFC/hash/duplicados.
4. Se persiste la carga y movimientos, opcionalmente el archivo en S3.
5. Conciliación automática compara montos/periodo con pólizas dentro de tolerancia; el usuario puede ajustar asignaciones manualmente.

```mermaid
flowchart TD
  A[Archivo PDF / CSV / XML de banco] --> B{Tipo}
  B -->|PDF| C[Extractor PDF + parser BBVA/genérico; IA opcional]
  B -->|CSV| D[Parser CSV y normalización de columnas]
  B -->|XML| E[Parser XML de estado de cuenta]
  C --> F[Validar empresa/RFC, periodo y duplicados]
  D --> F
  E --> F
  F --> G[Hash de carga y de movimiento]
  G --> H[(EstadoCuentaCarga + MovimientoBanco)]
  H --> I[Conciliación contra pólizas]
  I --> J[Asignación automática o corrección manual]
  J --> K[Resumen / reportes]
```

### Cálculos y consultas fiscales

Los endpoints reciben empresa y periodo, consultan facturas/operaciones/pólizas, aplican filtros de cancelación y tipo/origen, invocan servicios de cálculo y exponen salidas JSON/CSV. Ejemplo verificable: IVA provisional clasifica CFDI tipo I emitido como IVA trasladado y recibido como acreditable; notas tipo E restan; retenciones se descuentan del IVA a cargo; saldo a favor se obtiene si el neto es negativo. ISR acumula ingresos emitidos, resta notas tipo E, deducciones recibidas deducibles y pagos provisionales/pérdidas según la función. Estos cálculos dependen actualmente de datos CFDI y no se trasladan automáticamente a una captura manual.

### Persistencia y exportaciones

La base relacional mantiene empresa/usuario y eventos operativos. La carga de archivos puede conservar el original en columna de texto o en S3 dependiendo del flag; las respuestas API pueden almacenarse en IndexedDB del navegador. La exportación de empresa genera CSV y ZIP; reportes también exponen CSV y formatos descargables. El respaldo local de la aplicación es un respaldo complementario, no una réplica transaccional sincronizada.

## 6. Modelos y estructuras de datos

### Entidades principales

| Entidad / tabla | Campos/concepto principal | Relaciones e implicación |
|---|---|---|
| `Usuario` / `usuarios` | nombre, email único, hash de contraseña, rol, activo | Dueño de empresas; `created_at` aparece como `creado_en`. |
| `Empresa` / `empresas` | usuario, RFC, razón social, tipo y régimen fiscal, deducción, código postal, activo | RFC único por usuario; tenant raíz de la mayoría de los datos. |
| `Factura` / `facturas` | empresa, UUID, fecha emisión/timbrado, RFCs, tipo, subtotal/impuestos/total, moneda, concepto, estatus y XML/clave S3 | UUID único por empresa; fuente de varias vistas y cálculos. |
| `Poliza` / `polizas` | empresa, factura opcional, tipo, número, fecha/periodo, concepto y total | Tiene varias `MovimientoPoliza`; puede ligarse a factura o conciliación. |
| `MovimientoPoliza` / `movimientos_poliza` | cuenta, nombre, debe, haber y concepto | Partida contable de póliza; servicio valida partida doble. |
| `MapeoCuenta` / `mapeo_cuentas` | empresa, RFC opcional, tipo_regla, patrón y cuenta | Reglas por RFC, concepto o prefijo de clave SAT. |
| `ComisionBanco` | banco/empresa, tasas y parametrización bancaria | Configuración usada al generar partidas de comisión. |
| `EstadoCuentaCarga` | empresa, banco, nombre, hash, clave de archivo, conteo | Agrupa movimientos importados; eliminación en cascada lógica de movimientos. |
| `MovimientoBanco` | empresa/carga/banco, fecha, tipo, descripción, referencia, monto/saldo/hash, póliza y modo de conciliación | Unique `(empresa_id, hash_movimiento)`; tiene campos de timestamps. |
| `PeriodoFiscal` | empresa, tipo mensual/anual, año, mes | Unique por empresa/tipo/año/mes; agrupa operaciones/declaraciones. |
| `OperacionFiscal` | periodo/empresa/factura opcional, tipo, origen, referencia, contraparte, bases e impuestos | Origen incluye `cfdi`, `poliza` y `manual`; unique por empresa/origen/referencia. Es la pieza existente más cercana a una captura fiscal manual. |
| `DeclaracionFiscal` | tipo, estado, versión, bases, impuestos, cargos/favor, snapshot y relaciones a versión anterior | Conserva estado/versionado; ligada a historial. |
| `HistorialFiscal` | entidad afectada, acción, usuario, resumen, antes/después, motivo | Bitácora fiscal explícita. |
| `PagoProvisionalAnterior`, `PerdidaFiscal` | pagos por impuesto/ejercicio/mes y saldos de pérdidas | Ajustes manuales usados por cálculo ISR. |
| `CfdiComplementoPago` y `CfdiPagoDocumento` | UUID/total y documentos relacionados, parcialidad/saldos/pago | Dependencia directa de complemento CFDI. |
| `CfdiNomina`, `CfdiNominaLinea` | periodo, percepciones, deducciones, retenciones, líneas | Dependencia directa de complemento de nómina. |
| `CfdiClasificacionEspecial` | tipo (arrendamiento/intereses/dividendos), clave, descripción, importe | Clasificación derivada de factura/CFDI. |

### DTOs, interfaces y clases

- DTOs principales en `backend/app/schemas`: `UsuarioCreate`, `UsuarioActual`, `Token`, `EmpresaCreate/Update/Response`, `OperacionFiscalCreate/Response`, `PeriodoFiscalCreate/Response`, `DeclaracionFiscalCreate/Modificar/Response`, `HistorialFiscalResponse`, `PagoProvisionalCreate`, `PerdidaFiscalCreate/Response`, y contratos de mapeo/comisiones/facturas.
- `OperacionFiscalCreate` usa `Decimal` y rechaza bases/impuestos/total negativos; RFC contraparte debe tener longitud 12–13 cuando se provee.
- `PeriodoFiscalCreate` exige mes para periodo mensual y lo prohíbe en periodo anual. Año permitido: 2000–2100; mes: 1–12.
- Parsers bancarios implementan una interfaz con `can_parse(text)` y `parse(text, pdf_bytes)`; factoría selecciona parser BBVA o genérico y retorna `BankStatementModel` con movimientos validados (incluye confianza 0–1).
- No se identificó un contrato de repositorio formal ni un modelo generalizado de “registro contable manual”.

### Esquema y relaciones de almacenamiento

SQL relacional con claves foráneas, restricciones únicas e índices. El aislamiento multiempresa se hace primordialmente por `empresa_id` en tablas operativas y validación de propietario en endpoints. No todas las tablas incorporan `created_at`/`updated_at` de forma uniforme; conviven `creado_en`/`actualizado_en` con `created_at`/`updated_at`. Antes de clonar, definir convención común y conservar consultas históricas compatibles.

En la nueva versión, se recomienda que el registro principal tenga como mínimo: `id`, `empresa_id`, `fecha`, `tipo` (ingreso/egreso/ajuste), `concepto`, `descripcion`, `monto` decimal, `moneda`, `categoria/cuenta`, `estado`, `origen` (manual/import_excel), `created_by`, timestamps y una referencia de auditoría/importación. Los conceptos repetibles deben estar en una tabla hija si un movimiento puede incluir varias líneas. Validar montos en centavos con `Decimal`, no `float`.

## 7. Reglas de negocio actuales

### Identidad, empresa y permisos

- El email se normaliza a minúsculas para registro/login y es único.
- La contraseña se guarda como hash bcrypt; el token firmado incluye subject, email, rol y expiración.
- Usuario inactivo no puede autenticarse/usar dependencias protegidas.
- Empresa requiere RFC, razón social, tipo de persona y régimen; RFC se normaliza a mayúsculas y no puede duplicarse por usuario.
- Una empresa de otro usuario debe rechazarse; varias rutas vuelven a validar `empresa_id` contra `usuario_id`.
- Admin tiene rutas de administración que listan/activan/eliminan usuarios y ejecutan acciones por RFC; mantener permisos/alcance explícitos.

### CFDI

- Parser usa `defusedxml` y nombres de espacio CFDI 3.3/4.0 y complementos SAT.
- RFC empresa debe aparecer como emisor (venta) o receptor (compra); no se aceptan XML de otra empresa.
- Se exige UUID del Timbre Fiscal Digital y se normaliza en mayúsculas.
- Se evita UUID repetido en empresa y en el mismo lote; restricción SQL unique refuerza el control.
- El tipo de comprobante `P` se guarda como complemento de pago en lugar de factura regular; complementos de nómina y algunas clasificaciones también se registran por separado.
- UUID/estatus de cancelación intervienen en consultas fiscales; se excluye explícitamente CFDI cancelado y se tolera estatus nulo histórico.
- Límite máximo de carga individual, ZIP, número de XML en ZIP y bytes por XML se parametriza. El handler rechaza tipos/extensiones fuera de contrato.
- Los datos de conceptos e impuestos se derivan de atributos del documento; no existe garantía de que todo atributo opcional SAT se persista.

### Contabilidad y conciliación

- `validar_partida_doble` compara suma de Debe/Haber redondeada a dos decimales; desbalance genera excepción.
- Cuenta de póliza se busca primero por RFC del proveedor, luego por regla de concepto, clasificación automática por descripción y por prefijo/claves SAT; en ausencia de regla se aplica cuenta genérica. Hay un fallback fijo si falla clasificación.
- Algunas formas de pago se asignan a bancos/caja/cheque/tarjeta; comisiones pueden calcularse por tasa configurada. No asumir que los catálogos sean universales.
- El hash de movimiento evita duplicados por empresa; el hash de archivo evita cargas repetidas.
- Periodo bancario valida mes 1–12/año 2000–2100. Conciliación usa tolerancia configurable y asignación automática/manual.
- Parser genérico de estados de cuenta reconoce posibles cabeceras de fecha/descripción/referencia/monto, columnas separadas de cargo/abono o importe con signo; fechas y montos se normalizan y se rechazan filas incompletas.

### Fiscal y otras restricciones

- Periodos mensuales/anuales tienen forma exclusiva y son únicos por empresa/tipo/periodo.
- Operaciones fiscales tienen origen/referencia única por empresa.
- Importes en DTO fiscal están restringidos a valores no negativos salvo que el cálculo aplique una nota/crédito al agregar.
- La pérdida fiscal pendiente por defecto es monto original y no puede superar monto original; ejercicios y meses están acotados.
- ISR/IVA usa campos de factura, régimen, notas de crédito, deducibilidad, pagos previos y pérdidas; cálculos deben reescribirse para usar entradas manuales antes de retirar Factura.
- Declaraciones conservan versiones, estado de presentación y snapshot del cálculo; historial fiscal registra acciones/antes/después.

## 8. APIs y servicios

Todas las rutas de dominio se montan bajo `/api/v1`; las rutas autenticadas usan JWT bearer excepto registro/login y recuperación local. Las respuestas son JSON por defecto, con CSV/ZIP en endpoints de descarga. FastAPI genera OpenAPI/Swagger en ejecución. La tabla resume el inventario de rutas observado; parámetros adicionales se declaran en cada handler y no deben inferirse del nombre.

### Sistema y autenticación

| Método | Ruta | Entrada / salida principal |
|---|---|---|
| GET | `/` | Estado y mensaje del API. |
| GET | `/health` | Liveness `{status}`. |
| GET | `/ready` | Verifica conectividad de BD; 503 si falla. |
| POST | `/api/v1/auth/registro` | DTO usuario: crea cuenta, retorna perfil. |
| POST | `/api/v1/auth/login` | Formulario OAuth2 `username` (email) y password; retorna access token y tipo. |
| GET | `/api/v1/auth/me` | Token bearer; retorna perfil/rol/estado. |
| POST | `/api/v1/auth/recuperar-contrasena` | Clave de recuperación local, email y nueva contraseña; 204 si actualiza. |

### Rutas de dominio

| Router/prefijo | Métodos/rutas observados | Uso y parámetros representativos |
|---|---|---|
| `/admin` | GET `/usuarios`; PATCH `/usuarios/{usuario_id}/activo`; DELETE `/usuarios/{usuario_id}`; GET y DELETE `/rfc/{rfc}` | Administración; requiere permisos admin. |
| `/empresas` | POST `/`; GET `/`; GET `/{empresa_id}`; GET `/{empresa_id}/fiscal`; GET `/{empresa_id}/exportar`; GET `/{empresa_id}/exportar-csv`; PUT y DELETE `/{empresa_id}`; DELETE `/por-rfc/{rfc}`; DELETE `/{empresa_id}/periodo` | Datos/ID de empresa, RFC y periodo; listado paginado con `skip`, `limit` (máximo 100); validación de propiedad. Responde empresa(s), resumen fiscal, archivo ZIP/CSV o confirmación de purga/eliminación. |
| `/facturas` | POST `/subir-xml`; POST `/subir-zip`; GET `/`; DELETE `/{factura_id}`; GET `/{factura_id}/detalle`; POST `/{factura_id}/generar-poliza`; GET `/{factura_id}/poliza`; GET `/global` | Upload multipart y `empresa_id`; listados con filtros y detalle; resultados de procesamiento/póliza. Es la API principal a retirar/reemplazar. |
| `/cfdi-complementos` | GET `/pagos`; GET `/nominas`; GET `/retenciones-terceros` | Filtros por empresa/periodo; respuestas de complementos/retenciones. |
| `/conciliacion` | GET `/`, `/resumen`, `/estado-cuenta`; POST `/auto-conciliar`; PATCH `/movimientos/{movimiento_id}`; GET `/bancos-catalogo`, `/estados-cuenta`, `/movimientos`; POST `/estado-cuenta`; POST `/convertir-pdf-csv`; DELETE `/estados-cuenta/{carga_id}` | Empresa, periodo (`mes`, `anio`), banco, tolerancia (0–0.05); multipart para estado de cuenta; payload de asignación manual incluye `tipo_poliza`, `poliza_id`, `cuenta_contrapartida`, `nombre_contrapartida`, `concepto`. Responde resúmenes/movimientos, resultado de auto-conciliación, conversión o carga, catálogo o confirmación de eliminación. |
| `/configuracion` | POST `/mapeos`; GET `/mapeos/{empresa_id}`; GET `/comisiones-banco/{empresa_id}`; POST `/comisiones-banco`; PUT y DELETE `/comisiones-banco/{banco_id}` | Reglas por RFC/concepto/clave SAT y comisiones; cuerpos Pydantic. |
| `/fiscal` | GET `/isr`, `/iva`, `/resumen-sat`, `/anual`, `/ieps`, `/diot`, `/iva/detalle`, `/isr/detalle`, `/retenciones/detalle`, `/ish/detalle`, `/diferencias`, `/indicadores`; POST `/periodos`, `/operaciones`, `/declaraciones`, `/declaraciones/{declaracion_id}/presentar`, `/declaraciones/{declaracion_id}/modificar`, `/declaraciones/{declaracion_id}/cancelar`, `/pagos-provisionales`, `/perdidas-fiscales`, `/indicadores/revision`; GET `/periodos/{empresa_id}`, `/operaciones/{empresa_id}`, `/declaraciones/{empresa_id}`, `/historial/{empresa_id}`, `/tarifas-isr/{ejercicio}`, `/pagos-provisionales/{empresa_id}`, `/perdidas-fiscales/{empresa_id}`; GET y exportación `/diot/export` | Empresa, periodo, ejercicio y DTO fiscales; respuestas de cálculo, registros versionados o CSV según ruta. `/operaciones` acepta `origen=manual`, pero no representa por sí sola un CRUD completo de registros generales. |
| `/polizas` | POST `/diario`, `/desde-movimiento-banco`, `/generar-automatico`, `/generar-desde-factura/{factura_id}`; GET `/organizadas`, `/descargar-csv`, `/`, `/{poliza_id}` | Empresa, fechas/periodo, factura/movimiento y payload de póliza; lista, detalle y CSV. |
| `/reportes` | GET `/paquete-fiscal`, `/financiero`, `/desglose-gastos`, `/kpis`, `/global-kpis` | Empresa/periodo y parámetros de filtro; JSON/reportes o paquete descargable. |

**Integraciones externas:** S3 para originales si `S3_ENABLED`; OpenAI para análisis IA bancario; SAT/CFDI mediante parser/liberías SAT. No se encontró una integración bancaria transaccional directa; la conciliación parte de archivos importados.

## 9. Variables de entorno y configuración

Los nombres se obtienen de `backend/app/core/config.py`, los ejemplos y usos directos. El archivo de settings declara `env_file=None`: Pydantic lee el entorno del proceso, por lo que un `.env` local necesita ser cargado por la herramienta/compose/launcher; no se debe asumir que settings lo carga automáticamente. No copiar ni publicar valores de archivos locales `.env`.

| Variable | Propósito | Requerida/condición |
|---|---|---|
| `DATABASE_URL` | DSN MySQL o SQLite | Necesaria; contiene credenciales cuando se usa MySQL, mantener secreta. |
| `SECRET_KEY` | Firmar/verificar JWT | Necesaria en producción; mínimo 32 caracteres y única por entorno. Nunca reutilizar el valor por defecto de desarrollo. |
| `ALGORITHM` | Algoritmo JWT | Configuración; default de código `HS256`. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Vigencia del token | Configuración; código declara 480 min como default. |
| `LOCAL_PASSWORD_RESET_KEY` | Recuperación de contraseña local | Secreto opcional/funcionalidad de recuperación; requiere rotación y deshabilitar o sustituir en producción. |
| `ADMIN_EMAIL` | Identificación de admin en política de permisos | Configuración; revisar si el nuevo modelo seguirá usando email privilegiado. |
| `ENVIRONMENT`, `DEBUG` | Modo de ejecución y logging/errores | `DEBUG` debe ser falso en producción (validación explícita). |
| `CORS_ORIGINS` | Lista de orígenes permitidos | Configurar con dominios exactos; código acepta lista, JSON o coma-separado. |
| `DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW`, `DATABASE_POOL_TIMEOUT_SECONDS` | Pool SQLAlchemy no SQLite | Opcionales con defaults del código. |
| `REDIS_URL` | URL Redis declarada para Celery/servicios async | Opcional hasta activar worker; el uso real debe confirmarse antes de desplegar. |
| `S3_ENABLED`, `S3_BUCKET`, `AWS_REGION` | Almacenamiento opcional | Si habilitado exige bucket y credenciales IAM/chain AWS; no guardar claves AWS en código. |
| `MAX_XML_UPLOAD_BYTES`, `MAX_ZIP_UPLOAD_BYTES`, `MAX_XML_FILES_PER_ZIP`, `MAX_PDF_UPLOAD_BYTES` | Límites de archivos actuales | Retirar límites XML/ZIP si se eliminan cargas; establecer límite separado de Excel si se agrega. |
| `OPENAI_API_KEY` | Clave para agente de análisis de estado bancario | Opcional; buscada directamente desde settings o entorno por el módulo IA. |
| `VITE_API_URL` | URL base API para Vite | Requerida para frontend fuera de localhost; se compila en el cliente y no debe contener secretos. |

Archivos de infraestructura/configuración: `backend/.env.example`, Docker Compose, `backend/Dockerfile`, `backend/alembic.ini`, `frontend/.env.example`, `frontend/vite.config.js`, `frontend/vercel.json`, `render.yaml`, `infra/aws/smartcontable.yaml` y `.azure/deployment-plan.md`. En producción se requieren URL/API accesible, base de datos persistente, credenciales IAM si S3, dominios/CORS, secreto JWT, logging y estrategia de backup/restore.

## 10. Componentes reutilizables para la nueva aplicación

Las categorías se refieren a reutilización en una aplicación de captura manual, no a que el componente esté libre de dependencias de datos actuales.

| Categoría | Componentes | Motivo / trabajo necesario |
|---|---|---|
| **100% Reutilizable** | FastAPI app/lifespan y health checks; SQLAlchemy engine/session; Alembic como herramienta; JWT/password helpers; validación de usuario/empresa y controles de acceso después de revisión; cliente Axios; login y shell UI; UI genérica, navegación, formateo monetario/fechas, descarga de blobs, tests y pipeline frontend | Infraestructura y patrones independientes de XML. Corregir configuración, autorización, tenant scoping y convenciones antes de producción. |
| **Parcialmente Reutilizable** | Empresa/usuario; `OperacionFiscal` y sus schemas; `Poliza`/`MovimientoPoliza`; reportes e indicadores; clasificación/reglas de cuenta; conciliación; IndexedDB/backupCore; import/export actuales; layouts CompanyShell/Executive; comisiones y filtros por periodo | Tienen lógica útil, pero leen `Factura`, complementos o estructuras bancarias específicas; adaptar esquemas, CRUD, permisos, auditoría y cálculos. `OperacionFiscal` ya contempla origen manual, aunque no sustituye toda una entidad de captura. |
| **Dependiente del XML** | `sat_parser.py`; flujo `/facturas/subir-xml` y `/subir-zip`; validadores UUID/CFDI; almacenaje de XML/S3; utilidades de extraer conceptos/impuestos de XML; persistencia y rutas de complementos CFDI; componentes de carga/detalle CFDI; dependencias CFDI/SAT/XML usadas solo por ese flujo | No aporta valor directo a captura manual. Eliminar únicamente después de sustituir cada consumidor de campos CFDI, migrar/archivar datos y revisar imports/transitivas. |
| **Dependiente del XML** | Parser XML de estados de cuenta en `services/conciliacion.py` y `services/estados_cuenta.py`; rama XML de `/conciliacion/estado-cuenta` | Es XML no-CFDI, pero incumple el objetivo de no procesar XML. Mantener PDF/CSV de banco solo si sigue siendo requisito; su soporte no constituye captura manual de conceptos. |
| **Dependiente del dominio actual** | Tarifas/reglas SAT, tipos de comprobante, DIOT, ISR/IVA/IEPS, nómina, complementos, retenciones y reglas de deducibilidad | Reglas y lenguaje fiscal mexicano; se conservan solo si el nuevo producto mantiene ese alcance y deben recalcularse con fuente manual auditada. |
| **Dependiente del dominio actual** | Catálogo de bancos y parser BBVA, cuentas contables predeterminadas, reglas por claves SAT, campos de nómina y clasificación arrendamiento/intereses/dividendos | Enlazados a catálogos, instituciones o convenciones contables concretas; parametrizar/aislar si se conserva el dominio contable. |

La categoría **100% Reutilizable** es deliberadamente acotada: ningún módulo debe copiarse a producción sin pruebas de autorización, tenant isolation y configuración segura.

## 11. Análisis de migración y procesamiento XML

### Inventario de puntos XML comprobados

| Archivo | Clases/funciones/uso | Acoplamiento |
|---|---|---|
| `backend/app/services/sat_parser.py` | `parsear_xml_sat`, detección de versión/namespaces y extracción de CFDI, impuestos, conceptos, pagos, nómina y clasificaciones | Motor central XML CFDI; usa `defusedxml`. |
| `backend/app/api/v1/endpoints/facturas.py` | `procesar_xml_interno`, rutas `subir_xml` y `subir_zip`, validación de extensión, límites ZIP, lectura de miembros, clasificación por tipo y guardado | Ingesta HTTP, coordinación de persistencia, comprobación UUID y posibles pólizas. |
| `backend/app/services/cfdi_helpers.py` | `extraer_datos_xml`, `obtener_xml_factura`, `resumen_concepto_desde_datos`, `serializar_conceptos`, `validar_cfdi_empresa`, validación de UUID/duplicados, helpers RFC/tipo/estatus | El módulo mezcla parseo y algunas reglas reutilizables; separar normalización monetaria/contable del parsing. |
| `backend/app/services/polizas.py` | llamadas a `extraer_datos_xml` para concepto, impuestos, tipo y forma de pago al generar distintos tipos de póliza | Acoplamiento indirecto de generación de pólizas a contenido original XML. |
| `backend/app/services/informes_contables.py` | llamadas a `extraer_datos_xml` para informes/conceptos | Acoplamiento indirecto de informes a conceptos de CFDI. |
| `backend/app/services/conciliacion.py` | `parsear_estado_cuenta_xml(xml_bytes)` | Parser XML de estado de cuenta, distinto de CFDI. |
| `backend/app/services/estados_cuenta.py` | `_read_xml(path)` y despacho por extensión `.xml` dentro de utilidades de parsing | Parser XML genérico de estado de cuenta/documento; verificar llamadas activas al retirarlo. |
| `backend/app/api/v1/endpoints/conciliacion.py` | Importa `parsear_estado_cuenta_xml` y enruta extensión `.xml` en carga de estado de cuenta | Superficie HTTP XML no-CFDI. |
| `backend/app/services/file_storage.py` | `cfdi_object_key(empresa_id, uuid)` usa extensión XML; almacenamiento opcional y claves S3 | Convención de almacenamiento específica CFDI; el adaptador S3 podría sobrevivir con nuevo namespace de objetos. |
| `backend/app/models/factura.py` | `Factura.xml_contenido`, `archivo_s3_key`, UUID, tipo/atributos derivados de CFDI | Esquema de persistencia de CFDI y archivo original. |
| `backend/app/models/cfdi_complementos.py` | `CfdiComplementoPago.xml_contenido`/clave S3 y entidades de nómina/pagos/clasificación | Modelos exclusivamente ligados a complementos CFDI. |
| `backend/app/services/exportacion_empresa.py` | Exporta columna indicativa `tiene_xml`; empaqueta exportaciones en ZIP | Quitar/reemplazar campo y contenido XML del formato exportado. |
| `backend/requirements.txt`, `backend/Dockerfile` | Dependencias XML/SAT y librerías de compilación/headers XML en imagen | Eliminar solo tras revisar uso de `lxml` por PDF/u otras dependencias y reconstruir imagen. |
| `frontend/src/components/FileUploadModal.jsx`, `FacturaDetailModal.jsx`, `CompanyDetail.jsx` | Selección/carga, detalle y UI de facturas/CFDI | Sustituir por formularios de alta/edición y listado manual, evitando conservar campos sin semántica. |
| `frontend/src/utils/facturas.js`, `components/CfdiComplementosPanel.jsx`, paneles fiscales | Helpers/vistas que interpretan facturas o atributos SAT | Revisar cada vista; algunas utilidades de fecha, moneda y agrupación pueden extraerse a utilidades neutrales. |

Los nombres se presentan como inventario de símbolos y archivos identificados en el código. Confirmar llamadas restantes con búsqueda de imports durante la implementación. `sat_parser.py` además maneja CFDI 3.3 y 4.0; la documentación de producto menciona CFDI 4.0, pero el código conserva compatibilidad 3.3.

### Cómo desacoplarlo con bajo riesgo

1. Definir un contrato de dominio neutral (`Registro`, `LineaRegistro`, `Categoria`, `Cuenta`) y contratos de entrada manual/Excel. No usar `Factura` como nombre genérico.
2. Crear servicios de aplicación `crear_registro`, `editar_registro`, `eliminar_registro`, `listar_registros`, `importar_registros` y `exportar_registros`; que validen tenant/usuario, registren auditoría y llamen repositorios.
3. Implementar una capa anticorrupción/adaptador solo si se deben migrar facturas históricas: transformar los campos CFDI aprovechables a registros y conservar UUID/origen en campos de referencia opcionales. No conservar XML en el nuevo modelo. Si hay obligación legal de retención, definir archivo externo/retención separada y consentimiento antes de purgar.
4. Cambiar cálculos, informes y pólizas para leer la nueva entidad; mantener temporalmente una fuente/consulta unificada si es necesaria convivencia.
5. Desacoplar conciliación: eliminar la rama XML de banco; conservar parsers PDF/CSV solo si lo requiere el producto. Si el requerimiento es captura manual exclusiva, simplificar también el flujo de importación bancaria.
6. Retirar endpoints, pantallas y dependencias CFDI/SAT/XML una vez eliminados todos los consumidores y migrada la base.
7. No borrar migraciones históricas que ya pudieron aplicarse. Crear una migración nueva para tablas/columnas obsoletas; en una base nueva, el clon puede iniciar con un esquema limpio.

## 12. Diseño de la nueva versión

### Arquitectura propuesta

```mermaid
flowchart LR
  U[Usuario] --> WEB[React: formularios, listado, historial, reportes]
  WEB --> CLIENT[API client + validaciones de UI]
  CLIENT --> API[FastAPI /api/v1]
  API --> AUTH[JWT + permiso + empresa_id]
  API --> APP[Servicios: Registro, Auditoría, Excel, Reportes]
  APP --> VAL[Reglas: fecha, monto, moneda, categoría, periodo]
  APP --> REPO[Repositorios SQLAlchemy]
  REPO --> DB[(MySQL/SQLite)]
  APP --> HIST[Registro de auditoría e importaciones]
  APP --> XLS[Adaptador Excel: openpyxl]
  XLS --> WEB
  WEB --> IDB[(Respaldo local opcional)]
```

### Funcionalidades y contratos recomendados

- **Captura manual:** alta de un movimiento con empresa, fecha, tipo, concepto/categoría, descripción, importe, moneda y cuenta; líneas de detalle opcionales si se necesita desglosar conceptos.
- **Edición/eliminación:** endpoints `POST /registros`, `GET /registros`, `GET /registros/{id}`, `PATCH /registros/{id}`, `DELETE /registros/{id}`. Toda lectura/escritura filtra por empresa autorizada.
- **Historial:** tabla append-only con usuario, acción, fecha, snapshot antes/después y motivo; eliminar físicamente debe restringirse o convertirse en baja lógica/auditada conforme a política contable.
- **Importación Excel opcional:** endpoint multipart separado, plantilla versionada, vista previa/validación de filas, errores por fila y política explícita para duplicados; todo el lote se confirma de forma atómica o se ofrecen resultados parciales por contrato claro.
- **Exportación Excel:** filtros y orden idénticos a listado/reporte; formato xlsx con hoja de datos, encabezados, totales y metadatos de filtro; proteger contra fórmulas/inyección CSV/Excel al serializar texto.
- **Reportes:** resumen por periodo, categoría, tipo y moneda; agregados calculados del lado servidor usando Decimal; filtrar tenant, fechas y estado consistentemente.
- **Validaciones de negocio:** monto positivo o regla explícita para ajustes negativos; precisión decimal/escala; fecha válida; empresa activa/propia; moneda admitida; categoría/cuenta existente o descripción libre; no duplicar según clave de negocio; historial y permisos.
- **Separación de capas:** routers livianos, schemas DTO, services de caso de uso, repositories para ORM, modelos y eventos de auditoría.
- **Autorización:** usar usuario autenticado + `empresa_id`; nunca confiar en que el frontend oculte registros de otras empresas.

### Reutilización de la operación fiscal existente

`OperacionFiscal` y `OperacionFiscalCreate` ya contemplan `origen=manual`, cantidades, tipos de operación, periodo, contraparte y notas. La API actual permite crear/listar operaciones fiscales; no ofrece un CRUD completo genérico, y la entidad está orientada a declaración/DIOT. Reutilizarla únicamente si el nuevo alcance es estrictamente de captura fiscal agregada. Para movimientos contables generales, crear entidad propia y enlazar su resumen a operación fiscal/póliza por servicios explícitos, no mezclar responsabilidades.

### Modelo mínimo propuesto

- `Registro`: tenant, fecha, tipo, concepto, descripción, monto `Numeric(15,2)`, moneda, categoría/cuenta, origen, estado, created/updated, usuario creador.
- `RegistroLinea` (opcional): cantidad, concepto, importe, cuenta e impuestos si existe necesidad real de múltiples conceptos dentro de un movimiento.
- `HistorialRegistro`: entidad, id, acción, usuario, timestamp, motivo, estado antes/después.
- `Importacion`: empresa, archivo/metadatos, hash, fecha, estado, conteos y responsable; mantener el archivo temporal, salvo política de retención aprobada.
- `ReglaCategoria` (opcional): empresa, patrón/categoría, habilitada, prioridad, pero sin clasificación automática en primera fase si no se solicita.

## 13. Plan de refactorización

Estimación relativa para un desarrollador familiarizado con FastAPI/React; `S` = hasta 2 días, `M` = 3–5 días, `L` = 1–2 semanas, `XL` = más de 2 semanas. No incluye migración productiva de históricos, capacitación ni requisitos legales.

| Componente actual | Acción | Justificación técnica | Complejidad |
|---|---|---|---|
| React shell, rutas, login, API client | Reutilizar/Modificar | Mantener experiencia de autenticación y navegación; retirar rutas/componentes de factura. | M |
| Usuarios, empresas, JWT, permisos, tenancy | Reutilizar/Modificar | Base multiempresa necesaria; probar propiedad de empresa y revisar configuración de secretos/recuperación. | M |
| `Factura`, carga XML/ZIP, parser SAT y validadores UUID | Eliminar/Reemplazar | Sustituir fuente CFDI por entidad de captura manual; migración/retención de históricos se decide aparte. | XL |
| `CfdiComplementoPago`, nómina, líneas y clasificaciones especiales | Eliminar | Entidades con semántica exclusivamente CFDI. Exportar/migrar datos si hay obligación de consulta histórica. | L |
| `cfdi_helpers.py` | Reemplazar por utilidades neutras selectivas | Separar formatos/moneda/normalización reutilizable de parsing XML/UUID. | M |
| `OperacionFiscal` + schemas/endpoints | Reutilizar/Modificar | Ya soporta origen manual; agregar operaciones que falten solo para uso fiscal y mantenerla separada del registro genérico. | M |
| Pólizas y movimientos | Modificar | Permitir generación desde movimientos manuales y conservar validación de partida doble. | L |
| Clasificador y mapeos SAT/RFC | Modificar/Eliminar | Dejar reglas configurables por categoría/cuenta; quitar claves SAT y dependencias a proveedor/CFDI que no apliquen. | M |
| Conciliación y parsers banco PDF/CSV | Reutilizar/Modificar | Solo si los estados bancarios permanecen como función; retirar branch XML y reemplazar fuente objetivo. | L |
| Parser de estado de cuenta XML | Eliminar | Requisito expreso de eliminar procesamiento XML, aunque no sea CFDI. | S |
| Reportes/calculos fiscales/DIOT | Modificar/Reemplazar | Actualmente dependen de factura/CFDI; recalcular desde registros con reglas explícitas y validación contable. | XL |
| Reportes ejecutivos y componentes visuales | Reutilizar/Modificar | Conservar gráficos/layout; cambiar contratos de datos, filtros y significado. | M |
| S3 `file_storage` | Reutilizar/Modificar o eliminar | Reutilizar adaptador si se guardan Excel/importaciones; retirar claves `cfdi/` y cualquier XML. | S–M |
| Exportación CSV/ZIP de empresa | Modificar | Retirar columna XML y sumar Excel conforme a los nuevos datos. | M |
| IndexedDB / device backup | Reutilizar/Modificar | Adaptar stores y formatos a registros/historial; no guardar token en paquete. | M |
| `requirements.txt` CFDI/SAT/XML | Eliminar selectivamente | Reducir imagen y superficie; verificar dependencias transitivas y pruebas de PDF antes de quitar. | S |
| Migraciones Alembic | Modificar mediante nuevas migraciones | Preservar el historial ya publicado; agregar tablas de registro/auditoría y retirar columnas/tablas solo con política de datos. | L |
| Docker/configuración/health checks | Reutilizar/Modificar | Mantener deployment reproducible y revisar DB persistente, env, CORS y migraciones. | M |
| Tests backend/frontend | Reemplazar/Ampliar | Añadir CRUD/tenant/audit/Excel/reportes y retirar fixtures CFDI en nuevo producto. | L |

## 14. Guía para crear el nuevo proyecto

### Conservar

- `backend/app/core` para conexión, excepciones, logging, autenticación, dependencias y validadores de empresa, revisando su configuración.
- FastAPI, SQLAlchemy, Pydantic, Alembic, pytest, React/Vite, Axios, Tailwind, React Router y los componentes genéricos.
- Modelo `Usuario`, `Empresa`, roles/autorización y elementos de shell/dashboard que no dependan del vocabulario CFDI.
- `OperacionFiscal` solamente para el subdominio fiscal que aún se quiera soportar.
- `Poliza`/`MovimientoPoliza` y conciliación bancaria si el alcance contable las conserva; migrar sus servicios para aceptar nueva fuente.
- Utilidades de backup/IndexedDB, descargas y formateo tras adaptar su formato y verificar no exponer datos entre empresas.
- Docker/Alembic/test tooling, validando configuración de entorno y persistencia.

### Retirar o reemplazar

- Endpoints de carga y detalle XML/ZIP y parsers SAT.
- Modelos/tables de CFDI complementos/nómina si no se conservará consulta histórica.
- Todas las rutas de parser de estado de cuenta XML y funciones `_read_xml`/`parsear_estado_cuenta_xml`.
- Helpers y UI cuya única función sea interpretar atributos CFDI.
- Campos XML originales, claves de objeto `cfdi/`, columna `tiene_xml`, reglas dependientes de UUID y dependencias SAT que queden sin uso.
- Cálculos fiscales/reportes dependientes de facturas solo después de modelar sus equivalentes manuales y comparar resultados.

### Crear

1. Definir lenguaje ubicuo: `Registro`, `Concepto`, `Movimiento`, `Cuenta`, `Importacion`, `Auditoria`; evitar equivalencias ambiguas con `Factura`.
2. Crear modelos y migración inicial/futura, claves tenant, restricciones únicas, índices por empresa/fecha/tipo y auditoría.
3. Crear schemas de entrada/actualización/lectura con `Decimal`, límites de texto y validadores cruzados (empresa, periodo, tipo).
4. Crear repositorios con operaciones filtradas por `empresa_id`; servicios como única capa con reglas y commit/rollback consistente.
5. Crear endpoints CRUD y pruebas de autorización cruzada (usuario A no puede leer/editar/eliminar empresa B).
6. Crear UI de captura, listado filtrable, edición, borrado auditado, validación y estados vacíos/error/cargando.
7. Agregar importación Excel detrás de una vista previa (schema/plantilla versionada, límite de bytes/filas, formato de fechas y montos, errores por fila, dedupe y commit).
8. Agregar exportación Excel y reportes a partir del mismo servicio de filtros; probar sumas/conteos y evitar fórmulas inyectables en contenido.
9. Diseñar migración de datos históricos: mapping, dry-run, resumen de filas descartadas, respaldo y rollback; no transferir XML automáticamente a una app que lo elimina.
10. Retirar las dependencias y módulos antiguos con búsqueda de imports, ejecución de pruebas/lint/build y verificación de imagen Docker.

### Riesgos técnicos y mitigaciones

- **Cálculos dejan de cuadrar al quitar XML:** especificar reglas de impuestos y deducibilidad por entrada manual; implementar pruebas de caracterización y reconciliación.
- **Pérdida de históricos:** decidir explícitamente archivo, lectura de solo consulta o purga; exportar respaldo y aplicar migración reversible antes de borrar tablas.
- **Fuga entre empresas:** tenant filter en repositorio y pruebas negativas por usuario/empresa en cada endpoint.
- **Errores de moneda/Excel:** usar `Decimal`, redondeo explícito, formatos regionales e importación con preview/dry-run.
- **Duplicados e importación parcial:** hash estable, clave de idempotencia y contrato explícito de transacción/reintentos.
- **Auditoría insuficiente:** conservar historial antes/después, actor, fecha y motivo; no sobrescribir movimientos contabilizados sin workflow.
- **Documentación/despliegues divergentes:** confirmar proveedor/DB y quitar documentación de alternativas obsoletas; el README, render, AWS y el plan Azure no describen un único estado operativo.
- **Seguridad de configuración:** eliminar defaults inseguros, manejar secretos con el entorno/gestor de secretos, revisar CORS, llave de recuperación y logs.

## 15. Roadmap de desarrollo

| Fase | Objetivos | Entregables | Dependencias | Riesgos |
|---|---|---|---|---|
| **Fase 1: Preparación** | Confirmar alcance (contable general vs. fiscal), reglas de montos/periodos, si se conserva banco/póliza, estrategia de históricos, modelo de roles y despliegue | Mapa de datos fuente → destino; contrato de registro; decisión de retención; baseline de pruebas/backup; arquitectura aprobada | Decisiones de producto/contabilidad y revisión de datos | Cálculos fiscales no equivalentes si se desconoce el origen exacto; base/deploy divergentes. |
| **Fase 2: Refactorización** | Separar acceso ORM y lógica, tenant scoping, crear modelo/migraciones/auditoría y eliminar parsing XML de banco/CFDI conforme a plan | Repositorios/servicios neutrales, tablas nuevas, migraciones forward, rutas de prueba, entorno sin dependencia XML no utilizada | Fase 1; backup y decisión sobre convivencia/histórico | Migraciones destructivas o alteración de resultados antiguos. |
| **Fase 3: Captura manual** | Desarrollar alta, edición, baja lógica/auditada, consulta, filtros y validaciones | CRUD API, pantallas responsive, historial, pruebas de autorización y dominio | Modelo y servicios aprobados de Fase 2 | Validación incompleta, duplicados, filtros tenant incorrectos. |
| **Fase 4: Excel** | Importar opcionalmente y exportar registros con formato consistente | Plantilla versionada, preview/errores por fila, idempotencia, xlsx de salida, pruebas de límites/formatos | CRUD de Fase 3 y reglas de importación | Archivos corruptos/grandes, import parcial, fechas/montos regionales, fórmulas maliciosas. |
| **Fase 5: Reportes** | Crear resúmenes por periodo/tipo/categoría y, si aplica, reportes fiscales/contables desde la nueva fuente | Servicios de agregación, endpoints, dashboards y conciliación de totales; aprobación contable | Datos manuales estables; fórmula/definición de KPIs | Diferencia semántica respecto a reportes CFDI existentes; agregados no auditables. |
| **Fase 6: Producción** | Desplegar, observar, asegurar backups, documentar operación y retirar flujo antiguo | CI/CD, secretos externos, migración ensayada, monitoreo, backup/restore, runbooks y rollout/rollback | Fases 1–5, destino cloud confirmado y pruebas end-to-end | pérdida de datos, indisponibilidad, configuración insegura y operación sin soporte. |

### Criterios de salida sugeridos

- Fases 2–3: CRUD probado con dos empresas y usuarios distintos; ninguna consulta expone registros de otro tenant.
- Fase 4: importación repetida no duplica datos y cada fila rechazada devuelve motivo accionable.
- Fase 5: totales de pantalla, API y exportación coinciden en pruebas de dataset conocido.
- Fase 6: migración ejecutada en copia de respaldo, restauración probada y no hay rutas/dependencias de XML accesibles desde el producto nuevo.

## Apéndice A. Pruebas y comandos de validación

El repositorio incluye pruebas backend de parser SAT, cargas, fiscal, pólizas indirectamente vía conciliación, S3, backup/exportación y validaciones; y pruebas frontend de utilidades, navegación y flujos Playwright.

Comandos esperados desde las carpetas correspondientes:

```powershell
cd backend
pytest
```

```powershell
cd frontend
npm test
npm run lint
npm run build
npm run test:e2e
```

Para un clon, crear un ambiente desde manifiestos, configurar variables de entorno sin publicar secretos, ejecutar migraciones Alembic y validar `/health` y `/ready`. Para la refactorización, agregar pruebas específicas antes de quitar los tests existentes de CFDI.

## Apéndice B. Suposiciones que no deben confundirse con hechos implementados

- Que una carpeta exista no implica que contenga una funcionalidad terminada; `tasks/` y ciertas alternativas de despliegue son principalmente puntos de extensión/documentación.
- Que una operación fiscal tenga origen `manual` no implica que ya exista un flujo general de captura CRUD, historial completo o Excel.
- Que el parser tenga `defusedxml` no significa que todas las rutas XML usen el mismo parser seguro: los parsers de estado de cuenta usan `xml.etree.ElementTree` directamente y deben retirarse o revisarse.
- Que el modelo de entidad tenga empresa_id no basta para garantizar aislamiento; cada consulta y endpoint debe filtrar y verificar propiedad.
- Los valores por defecto de settings son conveniencias de desarrollo y no son configuración de producción; no incluir valores de `.env` o secretos en documentación, commits o respuestas.
