from abc import ABC, abstractmethod

class Exchange(ABC):

    name = None

    @abstractmethod
    def get_orderbooks(self):
        pass

    @abstractmethod
    def get_spot_orderbooks(self):
        pass

    @abstractmethod
    def get_instruments(self):
        pass

    @abstractmethod
    def futures_link(self, symbol):
        pass

    @abstractmethod
    def spot_link(self, symbol):
        pass

    @abstractmethod
    def tradingview_symbol(self, symbol, is_spot=False):
        pass