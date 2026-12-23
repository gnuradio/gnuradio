# Copyright 2008-2017 Free Software Foundation, Inc.
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-2.0-or-later
#


class TemplateArg(str):
    """
    A cheetah template argument created from a param.
    The str of this class evaluates to the param's to code method.
    The use of this class as a dictionary (enum only) will reveal the enum opts.
    The __call__ or () method can return the param evaluated to a raw python data type.
    """

    def __new__(cls, param, code=None):
        value = param.to_code() if code is None else code
        instance = str.__new__(cls, value)
        setattr(instance, '_param', param)
        setattr(instance, '_code', code)
        return instance

    def __getitem__(self, item):
        return str(self._param.get_opt(item)) if self._param.is_enum() else NotImplemented

    def __getattr__(self, item):
        if not self._param.is_enum():
            raise AttributeError()
        try:
            return str(self._param.get_opt(item))
        except KeyError:
            raise AttributeError()

    def __str__(self):
        if self._code is not None:
            return self._code
        return str(self._param.to_code())

    def __bool__(self):
        return bool(self._param.to_code())

    def __int__(self):
        if self._code is not None:
            evaluated = self._param.get_evaluated()
            if evaluated is not None:
                return int(evaluated)
        return int(self._param.to_code())

    def __float__(self):
        if self._code is not None:
            evaluated = self._param.get_evaluated()
            if evaluated is not None:
                return float(evaluated)
        return float(self._param.to_code())

    def __call__(self):
        return self._param.get_evaluated()
