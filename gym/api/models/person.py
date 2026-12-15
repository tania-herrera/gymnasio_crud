from django.conf import settings
from django.db import models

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
