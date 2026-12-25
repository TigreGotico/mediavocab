from pydantic import BaseModel


class Checked(BaseModel):
    """A model whose rules span fields. pydantic stores a value before it runs
    such a rule, so a refused assignment is undone here."""

    def __setattr__(self, name, value):
        values, given = self.__dict__.copy(), self.__pydantic_fields_set__.copy()
        try:
            super().__setattr__(name, value)
        except ValueError:
            object.__setattr__(self, "__dict__", values)
            object.__setattr__(self, "__pydantic_fields_set__", given)
            raise
