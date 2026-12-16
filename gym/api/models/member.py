from django.core.exceptions import ValidationError
from django.db import models


class Member(models.Model):
    person = models.OneToOneField("api.Person", on_delete=models.PROTECT)
    venue = models.ForeignKey("api.Venue", on_delete=models.PROTECT)
    status = models.BooleanField(default=True)

    class Meta:
        db_table = "member"

    def clean(self):
        super().clean()
        if self.person_id and not self.person.user_id:
            raise ValidationError(
                {
                    "person": (
                        "A member must be linked to a person with a Django account."
                    )
                }
            )

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)
