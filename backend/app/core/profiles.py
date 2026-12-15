"""Named connections shared between compatible roles. Defaults stay in the flat settings."""
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, model_validator

Role = Literal['agent', 'analysis', 'image']
PROVIDER_FIELDS = {'agent': 'agent_llm_provider', 'analysis': 'llm_provider', 'image': 'image_provider'}


def role_settings(settings, role: Role):
    """Default connections only inherit credentials from other default connections."""
    defaults = getattr(settings, '_defaults', None)
    if defaults is not None and role not in settings._library.selected:
        return defaults
    return settings


class Profile(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    id: str = Field(pattern=r'^[a-zA-Z0-9-]{1,64}$')
    name: str = Field(min_length=1, max_length=64)
    kind: Literal['llm', 'image']
    provider: Literal['openai_compatible', 'anthropic', 'ark']
    base_url: str = Field(max_length=512)
    model: str = Field(min_length=1, max_length=300)
    models: list[str] = Field(default_factory=list, max_length=100)
    extra_body: str = Field(default='', max_length=2048)
    # An omitted key retains the saved key. An explicitly empty one clears it.
    api_key: str | None = Field(default=None, repr=False, max_length=4096, pattern=r'^\S*$')

    @model_validator(mode='after')
    def validate_profile(self) -> Self:
        from app.core.chat_api import parse_extra_body

        if any(not model or len(model) > 300 for model in self.models):
            raise ValueError('invalid model name')
        self.models = list(dict.fromkeys(model for model in self.models if model != self.model))
        if self.provider != 'openai_compatible' and self.provider != ('ark' if self.kind == 'image' else 'anthropic'):
            raise ValueError('incompatible protocol')
        url = urlsplit(self.base_url)
        if url.scheme not in ('http', 'https') or not url.hostname or url.username or url.query or url.fragment:
            raise ValueError('invalid base URL')
        self.base_url = self.base_url.rstrip('/')
        if self.extra_body:
            if self.kind != 'llm' or self.provider != 'openai_compatible':
                raise ValueError('unsupported parameters')
            parse_extra_body(self.extra_body)
        return self

    def public(self) -> dict:
        key = self.api_key or ''
        return {**self.model_dump(exclude={'api_key'}), 'key_set': bool(key),
                'hint': f'…{key[-4:]}' if len(key) >= 12 else ''}


class ProfileLibrary(BaseModel):
    profiles: list[Profile] = Field(default_factory=list, max_length=200)
    selected: dict[Role, str] = Field(default_factory=dict)

    @model_validator(mode='after')
    def validate_library(self) -> Self:
        index = {p.id: p for p in self.profiles}
        names = {(p.kind, p.name.casefold()) for p in self.profiles}
        if len(index) != len(self.profiles) or len(names) != len(self.profiles):
            raise ValueError('duplicate profile')
        for role, uid in self.selected.items():
            if uid not in index or index[uid].kind != ('image' if role == 'image' else 'llm'):
                raise ValueError('invalid profile assignment')
        return self

    def retain_keys(self, previous: Self) -> None:
        old = {p.id: p for p in previous.profiles}
        for p in self.profiles:
            existing = old.get(p.id)
            if p.api_key is None and existing:
                if existing.api_key and (p.base_url, p.kind, p.provider) != (existing.base_url, existing.kind, existing.provider):
                    raise ValueError('key_required_for_new_endpoint')
                p.api_key = existing.api_key

    def active(self, role: Role) -> Profile | None:
        return next((p for p in self.profiles if p.id == self.selected.get(role)), None)

    def overrides(self) -> dict[str, str]:
        values = {}
        for role, field in PROVIDER_FIELDS.items():
            p = self.active(role)
            if not p:
                continue
            values[field] = p.provider
            if role == 'image':
                prefix = 'ark' if p.provider == 'ark' else 'openai_image'
            else:
                prefix = role + ('_anthropic' if p.provider == 'anthropic' else '_llm')
            values[prefix + '_base_url'] = p.base_url
            values[prefix + '_api_key'] = p.api_key or ''
            values['ark_image_model' if prefix == 'ark' else prefix + '_model'] = p.model
            if role == 'agent':
                values['agent_llm_extra_body'] = p.extra_body
        return values
