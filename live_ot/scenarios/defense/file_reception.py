"""Ground file-byte coverage: holes, overlap and retransmissions never inflate reception.

This is an evaluator, not an onboard detector. Completion additionally requires
an independently saved ground file to match the source hash.
"""
import hashlib


class FileReception:
    def __init__(self, size, sha256):
        if not isinstance(size, int) or size <= 0:
            raise ValueError('positive file size required')
        self.size = size
        self.sha256 = sha256
        self.data = bytearray(size)
        self.present = bytearray(size)
        self.unique = 0
        self.received = 0
        self.conflicts = 0
        self.complete_at = None
        self.last_time = None

    def accept(self, offset, data, elapsed_s):
        if not isinstance(offset, int) or offset < 0 or offset + len(data) > self.size:
            raise ValueError('file data outside manifest size')
        if elapsed_s < 0 or (self.last_time is not None and elapsed_s < self.last_time):
            raise ValueError('events must be processed in monotonic time order')
        self.last_time = elapsed_s
        self.received += len(data)
        for i, value in enumerate(data, offset):
            if self.present[i]:
                self.conflicts += self.data[i] != value
            else:
                self.present[i] = 1
                self.data[i] = value
                self.unique += 1
        if self.unique == self.size and self.complete_at is None:
            self.complete_at = elapsed_s
        return self.summary()

    def summary(self):
        return dict(expected_bytes=self.size, unique_received_bytes=self.unique,
                    received_payload_bytes=self.received,
                    duplicate_or_overlap_bytes=self.received-self.unique,
                    conflicting_bytes=self.conflicts,
                    reception_pct=100*self.unique/self.size,
                    coverage_complete_s=self.complete_at,
                    reconstructed_sha256_matches=(
                        hashlib.sha256(self.data).hexdigest() == self.sha256
                        if self.unique == self.size else None))
