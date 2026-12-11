# Sistema de gestión de gimnasio

Proyecto de equipo de Factoría F5 para desarrollar una API REST y una base de datos SQL que permitan gestionar las operaciones de un gimnasio.

## Objetivo

Desarrollar un sistema que permita gestionar la información y las operaciones principales de un gimnasio, incluyendo socios, planes, contrataciones, pagos y control de acceso, con posibilidad de incorporar funcionalidades complementarias según las prioridades y el tiempo disponible.

## Alcance funcional

El proyecto contempla el desarrollo de un sistema de gestión de gimnasio organizado en distintas áreas funcionales.

Para la entrega actual se priorizarán las funcionalidades principales de gestión de socios, planes, contrataciones, pagos y control de acceso. Otras funcionalidades se consideran posibles ampliaciones, sujetas al tiempo disponible y a las prioridades del equipo.

### Alcance principal

- **Gestión de socios:** registro y consulta de la información de los socios.
- **Gestión de planes:** administración de los planes, incluyendo su nombre, duración y precio.
- **Contrataciones:** registro y gestión de las contrataciones de los socios.
- **Pagos:** registro y consulta del pago asociado a cada contratación, contemplando un único pago por el importe completo.
- **Control de acceso:** gestión y validación del acceso de los socios al gimnasio, conforme a las condiciones de sus contrataciones y pagos.

### Ampliaciones previstas, condicionadas al tiempo disponible

- **Entrenadores, clases y reservas:** gestión de estas funcionalidades complementarias.
- **Gestión de varias sedes:** ampliación del sistema para contemplar diferentes ubicaciones.

### Fuera del alcance de esta entrega

- **Tarjetas o pulseras físicas de acceso:** no se contempla la integración ni el uso de estos dispositivos en esta versión del sistema.

### Consideraciones sobre el modelo de datos

El diagrama entidad-relación representa la estructura de datos prevista para el sistema y puede incluir entidades relacionadas con funcionalidades futuras.

Por tanto, la presencia de una entidad en el modelo de datos no implica necesariamente que la funcionalidad correspondiente vaya a implementarse en esta entrega.

El modelo contempla la relación entre empresas y sedes, aunque la gestión operativa de varias sedes se considera una ampliación futura.

## Documentación del proyecto

La documentación funcional, técnica y de desarrollo se mantiene en la **Wiki del repositorio**, que constituye el espacio de referencia para consultar su contenido actualizado.

[Consultar la Wiki del proyecto](https://github.com/tania-herrera/gymnasio_crud/wiki)

## Tecnologías y herramientas

El proyecto utiliza las siguientes tecnologías y herramientas:

- **Python** para el desarrollo de la API.
- **Django y Django Ninja** para la estructura de la aplicación y la exposición de los endpoints REST.
- **MySQL** como sistema de gestión de base de datos.
- **Docker y Docker Compose** para la configuración del entorno de desarrollo.
- **phpMyAdmin** para la administración de la base de datos.
- **Git y GitHub** para el control de versiones, la colaboración y la gestión del trabajo.

## Desarrollo y colaboración

El trabajo se organiza mediante Scrum, con historias de usuario, seguimiento del avance y revisión de los cambios mediante ramas y Pull Requests.
