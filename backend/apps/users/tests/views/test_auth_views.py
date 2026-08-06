import hashlib
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils.crypto import get_random_string
from rest_framework.test import APIClient
from rest_framework import status
from apps.users.models import user_device
from apps.sharing.models import access_audit_log