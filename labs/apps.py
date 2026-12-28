from django.apps import AppConfig


class LabsConfig(AppConfig):
    name='labs'

    def ready(self):
        from . import notifications
