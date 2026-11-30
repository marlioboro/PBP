"""Tutorial 10: token authentication for the Flutter client."""

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient, APITestCase

from main.models import Project


class TokenAuthAPITests(APITestCase):
    password = 'test-password-123'

    def setUp(self):
        Project.objects.all().delete()
        User = get_user_model()
        self.owner = User.objects.create_superuser('owner', password=self.password)
        self.regular = User.objects.create_user('regular', password=self.password)
        self.token_url = reverse('api:api_token_auth')
        self.logout_url = reverse('api:api_logout')
        self.projects_url = reverse('api:project-list')
        self.payload = {
            'title': 'Sortify AI', 'summary': 'Waste classifier.', 'category': 'data',
            'status': 'released', 'role': 'Developer', 'technologies': 'Flutter, Django',
            'project_url': '', 'thumbnail_url': '', 'featured': False,
        }

    def obtain_token(self, username):
        response = self.client.post(
            self.token_url, {'username': username, 'password': self.password}, format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data['token']

    def test_obtain_token_with_valid_and_invalid_credentials(self):
        token = self.obtain_token('owner')
        self.assertEqual(Token.objects.get(user=self.owner).key, token)
        wrong = self.client.post(
            self.token_url, {'username': 'owner', 'password': 'salah'}, format='json',
        )
        self.assertEqual(wrong.status_code, status.HTTP_400_BAD_REQUEST)

    def test_project_list_is_public(self):
        self.assertEqual(APIClient().get(self.projects_url).status_code, status.HTTP_200_OK)

    def test_owner_token_can_create_project_without_csrf(self):
        token = self.obtain_token('owner')
        client = APIClient(enforce_csrf_checks=True)
        client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        response = client.post(self.projects_url, self.payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Project.objects.filter(title='Sortify AI').exists())

    def test_regular_and_invalid_tokens_cannot_create_project(self):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Token {self.obtain_token('regular')}")
        self.assertEqual(client.post(self.projects_url, self.payload, format='json').status_code, 403)
        # Token yang tidak dikenal/dicabut dibalas 401 supaya Flutter minta login ulang.
        client.credentials(HTTP_AUTHORIZATION='Token tidak-valid')
        self.assertEqual(client.post(self.projects_url, self.payload, format='json').status_code, 401)
        self.assertFalse(Project.objects.exists())

    def test_logout_revokes_token(self):
        token = self.obtain_token('owner')
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        self.assertEqual(client.post(self.logout_url).status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Token.objects.filter(key=token).exists())
        # Token yang sudah dicabut tidak bisa dipakai lagi.
        self.assertEqual(client.post(self.logout_url).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_requires_authentication(self):
        self.assertEqual(APIClient().post(self.logout_url).status_code, status.HTTP_401_UNAUTHORIZED)
