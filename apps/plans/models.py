from django.db import models

from apps.core.models import SoftDeleteModel, TimeStampedModel

#/usr/local/lib/python3.14/site-packages/django/contrib/auth/decorators.py:38: DeprecationWarning:
#'asyncio.iscoroutinefunction' is deprecated and slated for removal in Python 3.16;
#use inspect.iscoroutinefunction() instead models.CheckConstraint


class Plan(TimeStampedModel, SoftDeleteModel):
    """
    Data-driven plans: MetaPlan, MetaMentor, MetaPlus.
    Never hardcode plan rules in views; read them from this table.
    """

    code = models.SlugField(max_length=50, unique=True)  # e.g., metaplan, metamentor, metaplus
    title = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    has_supporter = models.BooleanField(default=False)
    weekly_call_quota = models.PositiveSmallIntegerField(default=0)
    weekly_advisor_sessions = models.PositiveSmallIntegerField(default=1)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "plans_plan"
        ordering = ["sort_order", "id"]

    def __str__(self) -> str:
        return self.title


class PlanPricing(TimeStampedModel, SoftDeleteModel):
    class DurationMonths(models.IntegerChoices):
        ONE = 1, "۱ ماهه"
        THREE = 3, "۳ ماهه"
        SIX = 6, "۶ ماهه"
        NINE = 9, "۹ ماهه"

    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="pricings")
    duration_months = models.PositiveSmallIntegerField(choices=DurationMonths.choices)
    price_toman = models.BigIntegerField()
    old_price_toman = models.BigIntegerField(null=True, blank=True)

    class Meta:
        db_table = "plans_plan_pricing"
        constraints = [
            models.UniqueConstraint(
                fields=["plan", "duration_months"],
                name="unique_plan_duration",
            ),
            models.CheckConstraint(
                condition=models.Q(price_toman__gt=0),
                name="price_toman_positive",
            ),
        ]

    @property
    def discount_percent(self) -> int:
        if self.old_price_toman and self.old_price_toman > self.price_toman:
            return round(((self.old_price_toman - self.price_toman) / self.old_price_toman) * 100)
        return 0

    def __str__(self) -> str:
        return f"{self.plan.title} - {self.duration_months}m ({self.price_toman:,} Toman)"


