package com.settle.catalog.dto;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import java.util.List;

public record UpdateOnCallScheduleRequest(
        @NotNull Long fallbackContactId,
        List<@Valid ShiftRequest> shifts,
        // The schedule version the Admin loaded; a stale one is refused with 409 (#296).
        @NotNull Long expectedVersion
) {
}
