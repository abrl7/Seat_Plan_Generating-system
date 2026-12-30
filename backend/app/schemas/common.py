"""Types and base classes that the schemas share."""

from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
# Saved in capitals, so "bce" and "BCE" count as the same code.
Code = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_upper=True,
        min_length=1,
        max_length=20,
        pattern=r"^[A-Za-z0-9-]+$",
    ),
]


def blank_to_none(value: object) -> object:
    return None if isinstance(value, str) and not value.strip() else value


OptionalCode = Annotated[Code | None, BeforeValidator(blank_to_none)]
# Lowercase, so Ram@x.com and ram@x.com are the same address.
Email = Annotated[EmailStr, AfterValidator(str.lower)]
# The largest number a PostgreSQL integer column can hold.
MAX_ID = 2_147_483_647
RowId = Annotated[int, Field(ge=1, le=MAX_ID)]


class RequestModel(BaseModel):
    # Reject unknown fields, so a misspelled one isn't silently ignored.
    model_config = ConfigDict(extra="forbid")


class ReadModel(BaseModel):
    # Allows building the response straight from a database row.
    model_config = ConfigDict(from_attributes=True)

    id: int
