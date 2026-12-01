from django import forms
from unfold.widgets import UnfoldAdminIntegerFieldWidget, UnfoldAdminTextInputWidget

from games.models import AdventDay
from .models import ManualBonus


class ParticipantBonusForm(forms.ModelForm):
    class Meta:
        model = ManualBonus
        fields = ("points", "reason")
        widgets = {"points": UnfoldAdminIntegerFieldWidget(), "reason": UnfoldAdminTextInputWidget()}


class PlayerAnswerForm(forms.Form):
    def __init__(self, day, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.option_labels = {}
        self.single_choice = day.question_type == AdventDay.QuestionType.SINGLE
        if day.question_type == AdventDay.QuestionType.TEXT:
            self.fields["answer"] = forms.CharField(
                label="Ta réponse", max_length=4000,
                widget=forms.Textarea(attrs={"rows": 4}),
            )
        else:
            self.option_labels = dict(day.choices.values_list("pk", "text"))
            params = {"label": "Ta réponse", "choices": self.option_labels.items(), "coerce": int}
            if self.single_choice:
                self.fields["answer"] = forms.TypedChoiceField(widget=forms.RadioSelect, **params)
            else:
                self.fields["answer"] = forms.TypedMultipleChoiceField(
                    widget=forms.CheckboxSelectMultiple, **params,
                )

    def clean_answer(self):
        getlist = getattr(self.data, "getlist", None)
        if self.single_choice and getlist and len(getlist(self.add_prefix("answer"))) > 1:
            raise forms.ValidationError("Sélectionne une seule proposition.")
        return self.cleaned_data["answer"]

    def answer_values(self):
        answer = self.cleaned_data["answer"]
        if isinstance(answer, str):
            return {"answer_text": answer, "selected_choices": []}
        selected = set(answer if isinstance(answer, list) else [answer])
        return {
            "answer_text": "",
            "selected_choices": [
                {"id": pk, "text": label} for pk, label in self.option_labels.items() if pk in selected
            ],
        }
