# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""factory-boy factories for module 9 (training).

Every factory produces a row in its lifecycle's `draft` step. A test that needs
an active course walks it there with `activate()`, and a running campaign with
`launch()`, through the recorded transitions.
"""
import factory
from django.utils import timezone

from accounts.tests.factories import UserFactory
from training.constants import CAMPAIGN_RUNNING, CATALOGUE_ACTIVE, CourseType, Delivery
from training.models import Competency, TrainingCampaign, TrainingCourse


class TrainingCourseFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = TrainingCourse
        skip_postgeneration_save = True

    title = factory.Sequence(lambda n: f"Course {n}")
    course_type = CourseType.AWARENESS
    delivery = Delivery.ELEARNING
    validity_months = 12
    owner = factory.SubFactory(UserFactory)
    created_by = factory.SelfAttribute("owner")


class CompetencyFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Competency
        skip_postgeneration_save = True

    name = factory.Sequence(lambda n: f"Competency {n}")
    owner = factory.SubFactory(UserFactory)
    created_by = factory.SelfAttribute("owner")


class TrainingCampaignFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = TrainingCampaign
        skip_postgeneration_save = True

    name = factory.Sequence(lambda n: f"Training campaign {n}")
    course = factory.SubFactory(TrainingCourseFactory)
    due_date = factory.LazyFunction(lambda: timezone.localdate() + timezone.timedelta(days=30))


def activate(record, user=None):
    """Walk a draft course or competency to `active`."""
    user = user or getattr(record, "owner", None) or UserFactory(is_superuser=True)
    record.transition_to(CATALOGUE_ACTIVE, user)
    record.refresh_from_db()
    return record


def launch(campaign, users=(), user=None):
    """Name ``users`` as the audience, activate the course if needed and launch."""
    if users:
        campaign.audience_users.set(users)
    if campaign.course.workflow_state != CATALOGUE_ACTIVE:
        activate(campaign.course)
    campaign.transition_to(CAMPAIGN_RUNNING, user or campaign.course.owner)
    campaign.refresh_from_db()
    return campaign
