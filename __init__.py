from panel.gaza import GazaPanel
from panel.lamix import LamixPanel
from panel.lamix_api import LamixApiKeyPanel
from panel.standard import StandardPanel
from panel.purple import PurplePanel
from panel.konekta import KonektaPanel
from panel.flex import FlexPanel
from panel.ims import ImsPanel
from panel.calltime import CalltimePanel
from panel.generic import GenericPanel
from panel.ints9 import Ints9Panel
from panel.npanel import NpanelPanel
from panel.marko import MarkoPanel
from panel.inspanel import InspanelPanel
from panel.pscall import PscallPanel
from panel.basha import BashaPanel
from panel.rezz import RezzPanel
from panel.mbcs import MbcsPanel
from panel.greensms import GreenSmsPanel
from panel.smshadi import SmsHadiPanel
from panel.nexor import NexorPanel
from panel.xisora import XisoraPanel
from panel.otpapi import OtpApiPanel
from panel.tdhw import TdhwPanel
from panel.iprn import IprnPanel
from panel.teleroutex import TeleroutexPanel
from panel.route_core import RouteCorePanel

_KIND_MAP = {
    "gaza": GazaPanel,
    "lamix": LamixPanel,
    "lamix_api": LamixApiKeyPanel,
    "standard": StandardPanel,
    "purple2": PurplePanel,
    "konekta": KonektaPanel,
    "flex": FlexPanel,
    "ims": ImsPanel,
    "calltime": CalltimePanel,
    "generic": GenericPanel,
    "ints9": Ints9Panel,
    "npanel": NpanelPanel,
    "marko": MarkoPanel,
    "inspanel": InspanelPanel,
    "pscall": PscallPanel,
    "basha": BashaPanel,
    "rezz": RezzPanel,
    "mbcs": MbcsPanel,
    "greensms": GreenSmsPanel,
    "smshadi": SmsHadiPanel,
    "nexor": NexorPanel,
    "xisora": XisoraPanel,
    "otpapi": OtpApiPanel,
    "tdhw": TdhwPanel,
    "iprn": IprnPanel,
    "teleroutex": TeleroutexPanel,
    "route_core": RouteCorePanel,
}


def get_scraper_class(kind: str):
    cls = _KIND_MAP.get(kind)
    if cls is None:
        raise ValueError(
            f"Panel kind '{kind}' tidak dikenal. Tersedia:"
            f' {list(_KIND_MAP.keys())}'
        )
    return cls


__all__ = [
    'GazaPanel',
    'LamixPanel',
    'LamixApiKeyPanel',
    'StandardPanel',
    'PurplePanel',
    'KonektaPanel',
    'FlexPanel',
    'ImsPanel',
    'CalltimePanel',
    'GenericPanel',
    'Ints9Panel',
    'NpanelPanel',
    'MarkoPanel',
    'InspanelPanel',
    'PscallPanel',
    'BashaPanel',
    'RezzPanel',
    'MbcsPanel',
    'GreenSmsPanel',
    'SmsHadiPanel',
    'NexorPanel',
    'XisoraPanel',
    'OtpApiPanel',
    'TdhwPanel',
    'IprnPanel',
    'TeleroutexPanel',
    'RouteCorePanel',
    'get_scraper_class',
]