"""Contract model for US-07."""

from django.db import models


class Contract(models.Model):
    """A member's contract for an instalment plan."""

    member = models.ForeignKey(
        "api.Member",
        on_delete=models.PROTECT,
    )
    instalment_plan = models.ForeignKey(
        "api.InstalmentPlan",
        on_delete=models.PROTECT,
    )
    venue = models.ForeignKey(
        "api.Venue",
        on_delete=models.PROTECT,
    )
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()

    class Meta:
        db_table = "contract"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__gt=models.F("start_date")),
                name="contract_valid_dates",
            ),
        ]
