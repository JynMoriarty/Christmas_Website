
from django.core.exceptions import ValidationError
from django.forms.models import BaseInlineFormSet
from django import forms
from .models import AdventDay


class AnswerChoiceInlineFormSet(BaseInlineFormSet):

    def clean(self):

        super().clean()

        if any(self.errors):
            return

        day = self.instance
        if day.is_neutralized:
            return

        choices = []

        for form in self.forms:

            data = form.cleaned_data

            if not data:
                continue

            if data.get("DELETE"):
                continue

            if not data.get("text"):
                continue

            choices.append(data)

        # Réponse libre
        if day.question_type == AdventDay.QuestionType.TEXT:

            if choices:
                raise ValidationError(
                    "Une question à réponse libre "
                    "ne doit pas avoir de propositions."
                )

            return

        # Éviter les propositions identiques
        texts = [
            choice["text"].strip().casefold()
            for choice in choices
        ]

        if len(texts) != len(set(texts)):
            raise ValidationError(
                "Les propositions doivent être différentes."
            )

        correct_count = sum(
            1 for choice in choices
            if choice.get("is_correct")
        )

        # Choix unique
        if day.question_type == AdventDay.QuestionType.SINGLE:

            if correct_count > 1:
                raise ValidationError(
                    "Un choix unique ne peut avoir "
                    "qu'une seule bonne réponse."
                )

        # Autoriser les brouillons incomplets
        if not day.is_published:
            return

        # Minimum de propositions
        if len(choices) < 2:
            raise ValidationError(
                "Ajoute au moins deux propositions "
                "avant de publier cette question."
            )

        # Minimum de bonnes réponses
        if correct_count == 0:
            raise ValidationError(
                "Sélectionne au moins une bonne réponse."
            )

class AdventDayEditForm(forms.ModelForm):

    class Meta:

        model = AdventDay

        fields = (
            "title",
            "description",
            "image",
            "question_type",
            "expected_answer",
            "answer_explanation",
            "grading_notes",
            "starts_at",
            "ends_at",
            "points",
            "is_published",
            "is_neutralized",
        )

        widgets = {

            "description": forms.Textarea(
                attrs={"rows": 3}
            ),

            "expected_answer": forms.Textarea(
                attrs={"rows": 3}
            ),

            "answer_explanation": forms.Textarea(
                attrs={"rows": 4}
            ),

            "grading_notes": forms.Textarea(
                attrs={"rows": 4}
            ),

            "starts_at": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"type": "datetime-local"},
            ),

            "ends_at": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"type": "datetime-local"},
            ),
        }
