"""
Testes de carga do endpoint de cadastro de tratamentos.

Mede a latência da verificação **local** de interações (Camada 2),
que roda de forma síncrona no `POST /api/treatments/`.

Cenários:
    - 5 tratamentos ativos
    - 10 tratamentos ativos
    - 20 tratamentos ativos

SLA:
    - < 500ms em todos os cenários (pior caso = 20)

Observações:
    - O fallback (Camada 3) é **assíncrono** (Celery) e não entra na medição.
    - O teste é de **regressão**: garante que a latência não degradou.
      Não é benchmark absoluto (o ambiente de CI pode variar).
"""

import statistics
import time
import unittest
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.users.models import Profile, ProfileTypes, GenderBiologic
from apps.treatments.models import (
    MedicationsCatalog,
    MedicationInteraction,
    InteractionSeverity,
    Treatment,
    StatusTreatments,
    SchedulingMode,
)

User = get_user_model()


# Número de repetições para tirar uma mediana confiável
ITERATIONS = 5

# Limite de latência por requisição (ms)
SLA_MS = 500


def _percentile(values, p):
    """Percentil simples (sem dependência externa)."""
    if not values:
        return 0
    sorted_v = sorted(values)
    idx = int(round((p / 100) * (len(sorted_v) - 1)))
    return sorted_v[idx]


class InteractionLoadTest(TestCase):
    """
    Mede latência do POST /api/treatments/ com N tratamentos ativos.
    """

    @classmethod
    def setUpTestData(cls):
        # Catálogo base (uma vez por classe)
        cls.medications = []
        for i in range(25):
            med = MedicationsCatalog.objects.create(
                commercial_name=f'Medicamento {i:02d}',
                active_principle=f'Principio {i:02d}',
                anvisa_registration=f'9000000000{i:03d}',
            )
            cls.medications.append(med)

        # Cria interações uma única vez:
        # medications[N] interage com medications[0..N-1], para N=1..24
        for n in range(1, 25):
            for i in range(n):
                MedicationInteraction.objects.create(
                    medication_a=cls.medications[n],
                    medication_b=cls.medications[i],
                    severity=InteractionSeverity.MODERADA,
                    description=f'Interação {n}-{i}',
                )

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email=f'load{time.time()}@t.com', password='pass'
        )
        self.profile = Profile.objects.create(
            owner_user=self.user,
            profile_type=ProfileTypes.TITULAR,
            full_name='Load Test',
            gender_biologic=GenderBiologic.MASCULINO,
            date_of_birth='1990-01-01',
        )
        self.client.force_authenticate(user=self.user)
        self.url = reverse('treatment-list-create')

    def _setup_treatments(self, count):
        """
        Cria `count` tratamentos ativos para o perfil atual.

        As interações já existem (criadas em setUpTestData), então aqui só
        criamos os tratamentos — que não têm unique constraint e podem ser
        recriados a cada iteração sem conflito.
        """
        new_med = self.medications[count]

        for i in range(count):
            Treatment.objects.create(
                profile=self.profile,
                medication=self.medications[i],
                dosage_instruction='1x ao dia',
                start_datetime=timezone.now(),
                status=StatusTreatments.ATIVO,
            )

        return new_med

    def _payload(self, medication):
        return {
            'profile': str(self.profile.id),
            'medication': str(medication.id),
            'dosage_instruction': '1 comprimido',
            'scheduling_mode': SchedulingMode.HORARIO_FIXO,
            'specific_times': ['08:00'],
            'start_datetime': timezone.now().isoformat(),
            'end_datetime': (
                timezone.now() + timezone.timedelta(days=1)
            ).isoformat(),
        }

    def _measure(self, count):
        """Mede a latência da requisição `count` vezes e retorna estatísticas."""
        new_med = self._setup_treatments(count)
        payload = self._payload(new_med)

        latencies = []
        # Warm-up (primeira request aquece caches internos do Django)
        with patch(
            'apps.treatments.tasks.check_fallback_interactions_task.delay'
        ):
            with self.captureOnCommitCallbacks(execute=True):
                self.client.post(self.url, payload, format='json')

        # Cria um perfil novo a cada medição (evita acúmulo de tratamentos)
        for _ in range(ITERATIONS):
            self.profile.delete()  # soft delete cascateia filhos
            self.profile = Profile.objects.create(
                owner_user=self.user,
                profile_type=ProfileTypes.TITULAR,
                full_name='Load Test',
                gender_biologic=GenderBiologic.MASCULINO,
                date_of_birth='1990-01-01',
            )
            new_med = self._setup_treatments(count)
            payload = self._payload(new_med)

            start = time.perf_counter()
            with patch(
                'apps.treatments.tasks.check_fallback_interactions_task.delay'
            ):
                with self.captureOnCommitCallbacks(execute=True):
                    response = self.client.post(self.url, payload, format='json')
            elapsed_ms = (time.perf_counter() - start) * 1000

            self.assertEqual(
                response.status_code, status.HTTP_201_CREATED,
                f"Falha no cenário de {count} tratamentos: {response.data}"
            )
            latencies.append(elapsed_ms)

        return {
            'count': count,
            'min': min(latencies),
            'median': statistics.median(latencies),
            'p95': _percentile(latencies, 95),
            'max': max(latencies),
            'all': latencies,
        }

    def _log_stats(self, stats):
        """Imprime as estatísticas — útil para auditoria manual."""
        print(
            f"\n  N={stats['count']:>2} tratamentos | "
            f"min={stats['min']:.1f}ms | "
            f"median={stats['median']:.1f}ms | "
            f"p95={stats['p95']:.1f}ms | "
            f"max={stats['max']:.1f}ms"
        )

    # ─────────────────────────────────────────────────────
    # TESTES
    # ─────────────────────────────────────────────────────
    def test_load_5_treatments(self):
        """SLA: cadastro com 5 tratamentos ativos deve responder < 500ms."""
        stats = self._measure(5)
        self._log_stats(stats)
        self.assertLess(
            stats['max'], SLA_MS,
            f"SLA estourado com 5 tratamentos: max={stats['max']:.1f}ms",
        )

    def test_load_10_treatments(self):
        """SLA: cadastro com 10 tratamentos ativos deve responder < 500ms."""
        stats = self._measure(10)
        self._log_stats(stats)
        self.assertLess(
            stats['max'], SLA_MS,
            f"SLA estourado com 10 tratamentos: max={stats['max']:.1f}ms",
        )

    def test_load_20_treatments(self):
        """SLA: cadastro com 20 tratamentos ativos deve responder < 500ms."""
        stats = self._measure(20)
        self._log_stats(stats)
        self.assertLess(
            stats['max'], SLA_MS,
            f"SLA estourado com 20 tratamentos: max={stats['max']:.1f}ms",
        )

    @unittest.skipUnless(
        __import__('os').environ.get('RUN_PERF_REPORT') == '1',
        "Defina RUN_PERF_REPORT=1 para gerar o relatório completo",
    )
    def test_generate_performance_report(self):
        """Gera a tabela final para colar em docs/performance.md."""
        print("\n\n📊 RELATÓRIO DE PERFORMANCE — Verificação de Interações\n")
        print(f"{'N':>4} | {'min':>8} | {'median':>8} | {'p95':>8} | {'max':>8}")
        print("-" * 46)

        for n in (5, 10, 20):
            self.profile.delete()
            self.profile = Profile.objects.create(
                owner_user=self.user,
                profile_type=ProfileTypes.TITULAR,
                full_name='Load Test',
                gender_biologic=GenderBiologic.MASCULINO,
                date_of_birth='1990-01-01',
            )
            stats = self._measure(n)
            print(
                f"{n:>4} | "
                f"{stats['min']:>7.1f}ms | "
                f"{stats['median']:>7.1f}ms | "
                f"{stats['p95']:>7.1f}ms | "
                f"{stats['max']:>7.1f}ms"
            )