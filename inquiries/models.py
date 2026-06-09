from django.db import models
from accounts.models import User
from properties.models import Property

class Inquiry(models.Model):

    property = models.ForeignKey(
        Property,
        on_delete=models.CASCADE,
        related_name='inquiries'
    )

    customer_name = models.CharField(
        max_length=200
    )

    customer_phone = models.CharField(
        max_length=20
    )

    customer_email = models.EmailField(
        blank=True,
        null=True
    )

    message = models.TextField()

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"{self.customer_name} - {self.property.title}"


# Create your models here.
