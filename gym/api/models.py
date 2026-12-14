from django.conf import settings
from django.db import models


# TEMPORAL: sustituir por el modelo del compañero cuando esté en develop
class Company(models.Model):
    name = models.CharField(max_length=150)
    tax_id = models.CharField(max_length=20, unique=True)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    province = models.CharField(max_length=100, blank=True)
    zip_code = models.CharField(max_length=20, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    website = models.URLField(blank=True)
    currency = models.CharField(max_length=3, default="EUR")
    status = models.BooleanField(default=True)

    class Meta:
        db_table = "company"


# TEMPORAL: sustituir por el modelo del compañero cuando esté en develop
class Venue(models.Model):
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    name = models.CharField(max_length=150)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    province = models.CharField(max_length=100, blank=True)
    zip_code = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    status = models.BooleanField(default=True)

    class Meta:
        db_table = "venue"


class Person(models.Model):
    dni_nie = models.CharField(max_length=20, unique=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=150)
    date_of_birth = models.DateField()
    address = models.CharField(max_length=255, blank=True)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    status = models.BooleanField(default=True)

    class Meta:
        db_table = "person"


class Member(models.Model):
    person = models.OneToOneField(Person, on_delete=models.PROTECT)
    venue = models.ForeignKey(Venue, on_delete=models.PROTECT)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,  # evita borrar una sede, empresa o persona con registros dependientes
        null=True,
        blank=True,  # Indica que el campo puede quedar vacío en las validaciones de Django
    )
    status = models.BooleanField(default=True)

    class Meta:
        db_table = "member"
