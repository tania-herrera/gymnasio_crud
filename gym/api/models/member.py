from django.conf import settings
from django.db import models


class Member(models.Model):
    person = models.OneToOneField("api.Person", on_delete=models.PROTECT)
    venue = models.ForeignKey("api.Venue", on_delete=models.PROTECT)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,  # evita borrar una sede, empresa o persona con registros dependientes
        null=True,
        blank=True,  # Indica que el campo puede quedar vacío en las validaciones de Django
    )
    status = models.BooleanField(default=True)

    class Meta:
        db_table = "member"
