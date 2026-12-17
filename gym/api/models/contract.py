"""Contract model for US-07."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class Contract(models.Model):
    """A member's contract for an instalment plan."""

    member = models.ForeignKey(
        "api.Member",
        on_delete=models.PROTECT,
        verbose_name=_("Member"),
        help_text=_("The member for whom this contract is made."),
    )
    instalment_plan = models.ForeignKey(
        "api.InstalmentPlan",
        on_delete=models.PROTECT,
        verbose_name=_("Instalment Plan"),
        help_text=_("The instalment plan for this contract."),
    )
    venue = models.ForeignKey(
        "api.Venue",
        on_delete=models.PROTECT,
        verbose_name=_("Venue"),
        help_text=_("The venue for this contract."),
    )
    start_date = models.DateTimeField(
        verbose_name=_("Start Date"),
        help_text=_("The date when the contract starts."),
    )
    end_date = models.DateTimeField(
        verbose_name=_("End Date"),
        help_text=_("The date when the contract ends."),
    )

    class Meta:
        db_table = "contract"
        verbose_name = _("Contract")
        verbose_name_plural = _("Contracts")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__gt=models.F("start_date")),
                name="contract_valid_dates",
            ),
        ]
