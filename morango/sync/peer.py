"""
Transport-neutral values that describe the state of a sync peer.
"""

from morango.constants import transfer_stages
from morango.constants import transfer_statuses

# Field order for ``__slots__``, equality, hashing and ``repr``. The names match the
# ``TransferSession`` model fields and the ``TransferSessionSerializer`` keys.
_FIELDS = (
    "id",
    "filter",
    "push",
    "records_total",
    "records_transferred",
    "transfer_stage",
    "transfer_stage_status",
    "server_fsic",
    "client_fsic",
)

# Marks a required field, for which ``_check`` rejects ``None``.
_REQUIRED = object()


def _check(name, value, expected, default=_REQUIRED):
    if value is None:
        if default is _REQUIRED:
            raise ValueError(f"{name}: expected {expected.__name__}, got None")
        return default
    # bool is a subclass of int, so a JSON true would otherwise pass as a count.
    if not isinstance(value, expected) or (expected is int and isinstance(value, bool)):
        raise ValueError(f"{name}: expected {expected.__name__}, got {value!r}")
    return value


def _check_choice(name, value, choices):
    value = _check(name, value, str, default=None)
    if value is None:
        return None
    # The check runs on the stored form, because a str subclass can change its value in __str__.
    value = str(value)
    if value not in choices:
        raise ValueError(f"{name}: expected one of {sorted(choices)}, got {value!r}")
    return value


class PeerTransferSession(object):
    """
    The state of a transfer session as the peer stores it, which can differ from the local
    ``TransferSession`` row with the same ID.

    Fields:

    - ``id``: The transfer session ID, which the local and peer rows share.
    - ``filter``: The serialized ``Filter``, which lists the partitions that the transfer covers.
    - ``push``: ``True`` if the client sends records to the server, ``False`` for a pull.
    - ``records_total``: The number of Buffer records that the producer queued for the transfer.
    - ``records_transferred``: The number of records sent so far. On a pull, the client uses it
      as the offset of the next chunk.
    - ``transfer_stage``: The current stage of the peer's transfer session, or ``None``.
    - ``transfer_stage_status``: The status of the peer in ``transfer_stage``, or ``None``.
    - ``server_fsic``: The JSON-encoded FSICs of the instance in the server role of the sync
      session.
    - ``client_fsic``: The JSON-encoded FSICs of the instance in the client role of the sync
      session.

    The FSIC fields name the roles in the sync session, not the peer and the local instance.
    """

    __slots__ = tuple("_" + name for name in _FIELDS)

    def __init__(
        self,
        id,
        filter,
        push,
        records_total=0,
        records_transferred=0,
        transfer_stage=None,
        transfer_stage_status=None,
        server_fsic="{}",
        client_fsic="{}",
    ):
        """
        :raises ValueError: If a field has the wrong type, a required field is ``None``, or the
            stage or status is not a known constant
        """
        self._id = _check("id", id, str)
        self._filter = _check("filter", filter, str)
        self._push = _check("push", push, bool)
        self._records_total = _check("records_total", records_total, int, default=0)
        self._records_transferred = _check(
            "records_transferred", records_transferred, int, default=0
        )
        self._transfer_stage = _check_choice("transfer_stage", transfer_stage, transfer_stages.ALL)
        self._transfer_stage_status = _check_choice(
            "transfer_stage_status", transfer_stage_status, transfer_statuses.ALL
        )
        self._server_fsic = _check("server_fsic", server_fsic, str, default="{}")
        self._client_fsic = _check("client_fsic", client_fsic, str, default="{}")

    @classmethod
    def from_api_json(cls, data):
        """
        Build the value from a ``TransferSessionSerializer`` response of a network peer.

        :param data: The decoded JSON response
        :type data: dict
        :raises ValueError: If ``data`` is not a dict, or a field is invalid
        """
        if not isinstance(data, dict):
            raise ValueError(f"expected a dict of transfer session fields, got {data!r}")
        # A legacy peer sends no stage keys, so a missing key must mean None.
        return cls(**{name: data.get(name) for name in _FIELDS})

    @classmethod
    def from_model(cls, transfer_session):
        """
        Build the value from a ``TransferSession`` instance by reading its attributes only, so it
        accepts an unsaved instance or one from any database alias. A deferred field still makes
        Django load it from the database.

        :type transfer_session: morango.models.core.TransferSession
        :raises ValueError: If a field is invalid
        """
        return cls(**{name: getattr(transfer_session, name) for name in _FIELDS})

    @property
    def id(self):
        return self._id

    @property
    def filter(self):
        return self._filter

    @property
    def push(self):
        return self._push

    @property
    def records_total(self):
        return self._records_total

    @property
    def records_transferred(self):
        return self._records_transferred

    @property
    def transfer_stage(self):
        return self._transfer_stage

    @property
    def transfer_stage_status(self):
        return self._transfer_stage_status

    @property
    def server_fsic(self):
        return self._server_fsic

    @property
    def client_fsic(self):
        return self._client_fsic

    def _key(self):
        return tuple(getattr(self, name) for name in _FIELDS)

    def __eq__(self, other):
        if type(other) is not type(self):
            return NotImplemented
        return self._key() == other._key()

    def __ne__(self, other):
        result = self.__eq__(other)
        if result is NotImplemented:
            return result
        return not result

    def __hash__(self):
        return hash(self._key())

    def __repr__(self):
        fields = ", ".join(f"{name}={getattr(self, name)!r}" for name in _FIELDS)
        return f"{type(self).__name__}({fields})"
