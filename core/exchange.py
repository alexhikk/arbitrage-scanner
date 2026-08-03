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