from machine import Pin, I2C, ADC
from fifo import Fifo
from piotimer import Piotimer
from ssd1306 import SSD1306_I2C
import micropython
import time

micropython.alloc_emergency_exception_buf(200)

class HeartRateMonitor:
    def __init__(self):
        self.i2c = I2C(1, scl=Pin(15), sda=Pin(14), freq=400000)
        self.oled = SSD1306_I2C(128, 64, self.i2c)
        self.adc = ADC(Pin(26))
        self.led = Pin(22, Pin.OUT)
        self.sw1 = Pin(8, Pin.IN, Pin.PULL_UP)
        
        self.samples_fifo = Fifo(2000, typecode='H') 
        self.timer = Piotimer(mode=Piotimer.PERIODIC, freq=250, callback=self._adc_callback)
        
        self.bpm = 0
        self.last_peak_time = 0
        self.prev_sample = 0
        self.measuring = False

    def _adc_callback(self, timer):
        try:
            self.samples_fifo.put(self.adc.read_u16())
        except:
            pass

    def show_start_screen(self):
        self.oled.fill(0)
        self.oled.text("Heart Rate Monitor", 5, 10)
        self.oled.text("Press SW1 to Start", 5, 30)
        self.oled.show()

    def calibrate_sensor(self):
        while self.samples_fifo.has_data():
            self.samples_fifo.get()
            
        init_samples = []
        while len(init_samples) < 250:
            if self.samples_fifo.has_data():
                init_samples.append(self.samples_fifo.get())
                
        self.prev_sample = init_samples[-1]
        self.last_peak_time = 0

    def process_data(self):
        if self.samples_fifo.has_data():
            val = self.samples_fifo.get()
            
            slope = val - self.prev_sample
            
            if slope < 0 and self.prev_sample > 30000:
                current_time = time.ticks_ms()
                
                if self.last_peak_time != 0:
                    time_diff = time.ticks_diff(current_time, self.last_peak_time)
                    if 300 < time_diff < 2000:
                        self.bpm = int(60000 / time_diff)
                        self.led.value(1)
                        time.sleep_ms(50)
                        self.led.value(0)
                self.last_peak_time = current_time
                
            self.prev_sample = val

    def update_display(self):
        self.oled.fill(0)
        self.oled.text("Measuring...", 0, 0)
        self.oled.text(f"HR: {self.bpm} BPM", 0, 20)
        self.oled.text("Press SW1 to Stop", 0, 50)
        self.oled.show()

    def run(self):
        self.show_start_screen()
        
        while True:
            if self.sw1.value() == 0:
                self.measuring = not self.measuring
                if self.measuring:
                    self.oled.fill(0)
                    self.oled.text("Calibrating...", 0, 24)
                    self.oled.show()
                    self.calibrate_sensor() 
                    self.bpm = 0
                else:
                    self.show_start_screen()
                time.sleep_ms(300)
                
            if self.measuring:
                self.process_data()
                self.update_display()

if __name__ == "__main__":
    monitor = HeartRateMonitor()
    monitor.run()
