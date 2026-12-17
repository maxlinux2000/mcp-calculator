# Componentes de terceros

El repositorio **no incluye** código, binarios ni datos de terceros. El icono (`assets/icon.svg`)
es obra propia y se publica con la misma licencia que el resto (GPL-3.0-or-later).

Durante la instalación, `pip` descarga de PyPI, dentro del entorno virtual `.venv` del servidor,
la librería `mcp` y sus dependencias. Todas tienen licencias compatibles con la GPL 3.0:

| Paquete | Licencia | Origen |
| --- | --- | --- |
| mcp | MIT | https://github.com/modelcontextprotocol/python-sdk |
| annotated-types | MIT | https://github.com/annotated-types/annotated-types |
| anyio | MIT | https://github.com/agronholm/anyio |
| attrs | MIT | https://github.com/python-attrs/attrs |
| certifi | MPL-2.0 | https://github.com/certifi/python-certifi |
| click | BSD-3-Clause | https://github.com/pallets/click |
| colorama (solo Windows) | BSD-3-Clause | https://github.com/tartley/colorama |
| h11 | MIT | https://github.com/python-hyper/h11 |
| httpcore | BSD-3-Clause | https://github.com/encode/httpcore |
| httpx | BSD-3-Clause | https://github.com/encode/httpx |
| httpx-sse | MIT | https://github.com/florimondmanca/httpx-sse |
| idna | BSD-3-Clause | https://github.com/kjd/idna |
| jsonschema | MIT | https://github.com/python-jsonschema/jsonschema |
| jsonschema-specifications | MIT | https://github.com/python-jsonschema/jsonschema-specifications |
| pydantic | MIT | https://github.com/pydantic/pydantic |
| pydantic-core | MIT | https://github.com/pydantic/pydantic-core |
| pydantic-settings | MIT | https://github.com/pydantic/pydantic-settings |
| PyJWT | MIT | https://github.com/jpadilla/pyjwt |
| python-dotenv | BSD-3-Clause | https://github.com/theskumar/python-dotenv |
| python-multipart | Apache-2.0 | https://github.com/Kludex/python-multipart |
| pywin32 (solo Windows) | PSF-2.0 | https://github.com/mhammond/pywin32 |
| referencing | MIT | https://github.com/python-jsonschema/referencing |
| rpds-py | MIT | https://github.com/crate-py/rpds |
| sse-starlette | BSD-3-Clause | https://github.com/sysid/sse-starlette |
| starlette | BSD-3-Clause | https://github.com/Kludex/starlette |
| typing-extensions | PSF-2.0 | https://github.com/python/typing_extensions |
| typing-inspection | MIT | https://github.com/pydantic/typing-inspection |
| uvicorn | BSD-3-Clause | https://github.com/Kludex/uvicorn |

Lista obtenida de los metadatos de los paquetes instalados (`mcp` 1.30). Las versiones exactas
dependen de lo que resuelva `pip` con `requirements.txt` (`mcp>=1.10,<2`).
