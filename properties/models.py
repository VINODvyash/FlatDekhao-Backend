
from django.db import models
from accounts.models import User


class Property(models.Model):

    PROPERTY_TYPES = (
        ('1BHK', '1BHK'),
        ('2BHK', '2BHK'),
        ('3BHK', '3BHK'),
        ('PG', 'PG'),
        ('Villa', 'Villa'),
    )

    LISTING_TYPES = (
        ('rent', 'Rent'),
        ('sale', 'SALE'),
    )

    listing_type = models.CharField(
    max_length=10,
    choices=LISTING_TYPES,
    default='sale'
    )

    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='properties'
    )

    title = models.CharField(max_length=255)

    description = models.TextField()

    property_type = models.CharField(
        max_length=20,
        choices=PROPERTY_TYPES
    )



    PROPERTY_STATUS = (
        ('available', 'Available'),
        ('sold', 'Sold'),
    )

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )


    state = models.CharField(max_length=100)

    city = models.CharField(max_length=100)

    area = models.CharField(max_length=100)

    sector = models.CharField(max_length=100)

    address = models.TextField()

    bedrooms = models.IntegerField(default=1)

    bathrooms = models.IntegerField(default=1)

    furnished = models.BooleanField(default=False)

    parking = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    status = models.CharField(
        max_length=20,
        choices=PROPERTY_STATUS,
        default='available'
    )


    def __str__(self):
        return self.title
    
class PropertyImage(models.Model):

    property = models.ForeignKey(
        Property,
        on_delete=models.CASCADE,
        related_name='images'
    )

    image = models.ImageField(
        upload_to='property_images/'
    )

    def __str__(self):
        return self.property.title


# class Inquiry(models.Model):

#     property = models.ForeignKey(

    
#     Property,
#     on_delete=models.CASCADE,
#     related_name='inquiries'
# )
    
#     customer_name = models.CharField(max_length=100)
#     phone = models.CharField(max_length=15)
#     email = models.EmailField(
#         blank=True,
#         null=True
#     )

#     message = models.TextField()
#     created_at = models.DateTimeField(
#         auto_now_add = True
#     )

#     def __str__(self):
#         return self.customer_name


# Create your models here.


 