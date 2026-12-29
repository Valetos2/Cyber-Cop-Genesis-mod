"""Prevent the 11th floor quad from overwriting the lamp list on MD 39t03."""
from hashlib import sha256
from struct import pack_into

SOURCE = 'ae0a49ecac1bbb687ae254c826aed8d0fd497ab1de1df406e90b558f839c39a8'
GUARDED = '6a2b92e6fd9431b95d698d9906068f8456312207b5c8a5a3854a826bb184a6ec'
APPEND = 0xcfa4
LIMIT_BRANCH = 0xcfb4
QUADS = 0xffff5284
LAMPS = QUADS + 10 * 18


def checksum(data):
    return ((sum(data[512::2]) << 8) + sum(data[513::2])) & 65535


def guarded(source):
    if sha256(source).hexdigest() != SOURCE:
        raise ValueError('Expected MD 39t03 (130D)')
    result = bytearray(source)
    # CMPA.L #end,A1. Keep the existing skip target and reject equality.
    if result[LIMIT_BRANCH-6:LIMIT_BRANCH+2] != bytes.fromhex('b3fcffff53386e10'):
        raise ValueError('Unexpected quad limit')
    result[LIMIT_BRANCH] = 0x6c  # BGT.S -> BGE.S
    pack_into('>H', result, 398, checksum(result))
    if sha256(result).hexdigest() != GUARDED:
        raise ValueError('Unexpected guard result')
    return bytes(result)
