# VisionQ v2

VisionQ v2 is a project in development for surface-defect inspection. In the planned workspace, users will select a defect type, submit up to 25 images, review marked-up results, and ask plain-text questions about defects and using VisionQ.

The [local development guide](docs/development.md) starts the model-free React and FastAPI workspace with a private PostgreSQL database. Inspection and Chat are previews.

The v2 implementation starts from scratch. Its architecture follows VisionQ
v1’s separation of the web interface, API, background processing, data, and
deployment.

See the [documentation index](docs/README.md) for the v2 system design and the
historical v1 release.
