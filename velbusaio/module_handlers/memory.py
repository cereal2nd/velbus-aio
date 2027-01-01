"""Memory data and module-name assembly handlers."""

from __future__ import annotations

from velbusaio.helpers import handle_match
from velbusaio.led_pwm import led_pwm_device_type_addresses, refresh_led_pwm_layout
from velbusaio.memory import join_address
from velbusaio.messages.memory_data import MemoryDataMessage
from velbusaio.messages.memory_data_block import MemoryDataBlockMessage
from velbusaio.module_handlers._updates import ChannelUpdateMixin


class MemoryHandlersMixin(ChannelUpdateMixin):
    """Handlers for EEPROM memory read replies."""

    async def _process_memory_data_block_message(
        self, message: MemoryDataBlockMessage
    ) -> None:
        if self._memory is not None:
            self._memory.feed_message(message)
        addr = f"{message.high_address:02X}{message.low_address:02X}"
        if "Memory" not in self._data:
            return
        # TODO this can also be SensorName, implement that also
        if "ModuleName" not in self._data["Memory"]:
            return
        addr_data = self._data["Memory"]["ModuleName"]
        if isinstance(self._name, str):
            # Name already fully assembled, nothing to do
            return
        # Parse address ranges: "00DD-00E9;01DD-01E9;02DD-02E9;03DD-03E9;04DD-04E8"
        ranges = []
        byte_offset = 0
        for block in addr_data.split(";"):
            start_str, end_str = block.split("-")
            start_addr = int("0x" + start_str, 0)
            end_addr = int("0x" + end_str, 0)
            ranges.append((start_addr, end_addr, byte_offset))
            byte_offset += end_addr - start_addr + 1
        # Check if incoming address falls within any range
        incoming_addr = int("0x" + addr, 0)
        for start_addr, end_addr, range_byte_offset in ranges:
            if start_addr <= incoming_addr <= end_addr:
                # Calculate the byte position within the overall module name
                position_in_range = incoming_addr - start_addr
                base_position = range_byte_offset + position_in_range
                # Store each byte in the temporary buffer, not in _name itself.
                # _name is only set to a string once all bytes have been received.
                for i, byte_val in enumerate(message.data):
                    char_position = base_position + i
                    self._name_buffer[char_position] = chr(byte_val)
                # Check if all expected bytes have been received
                total_bytes = ranges[-1][2] + (ranges[-1][1] - ranges[-1][0] + 1)
                if len(self._name_buffer) >= total_bytes:
                    # All bytes received: assemble the name string, skip 0xFF (unprogrammed bytes)
                    self._name = "".join(
                        str(x) for x in self._name_buffer.values() if x != chr(0xFF)
                    )
                    self._name_buffer = {}  # release buffer
                    await self._cache()
                break

    async def _process_memory_data_message(self, message: MemoryDataMessage) -> None:
        if self._memory is not None:
            self._memory.feed_message(message)
        if self._data.get("LedPwm"):
            addr_int = join_address(message.high_address, message.low_address)
            if addr_int in led_pwm_device_type_addresses(self):
                await refresh_led_pwm_layout(self)
        addr_int = join_address(message.high_address, message.low_address)
        addr = f"{message.high_address:02X}{message.low_address:02X}"
        if "Memory" not in self._data:
            return
        if "Address" not in self._data["Memory"]:
            return
        if addr not in self._data["Memory"]["Address"]:
            return
        mdata = self._data["Memory"]["Address"][addr]
        if "Match" in mdata:
            for chan, chan_data in handle_match(mdata["Match"], message.data).items():
                data = chan_data.copy()
                # Special handling for 16-bit PulsePerUnits
                if "PulsePerUnits" in data:
                    current_pulses = getattr(self._channels[chan], "_pulses", 0) or 0
                    # If this is the high byte (even address in VMB8IN)
                    if addr_int % 4 == 0:  # 02E8, 02EC...
                        new_pulses = (message.data << 8) + (current_pulses & 0xFF)
                    else:  # 02E9, 02ED...
                        new_pulses = (current_pulses & 0xFF00) + message.data
                    data["pulses"] = new_pulses
                await self._update_channel(chan, data)
