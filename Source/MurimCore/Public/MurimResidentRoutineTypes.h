#pragma once

#include "MurimCoreTypes.h"

/** The seven parts of a day (v0.4.0). A person's day runs from dawn to dawn, so the night ends the day it follows. */
enum class EMurimDayPart : uint8
{
	Dawn,
	Morning,
	Midday,
	Afternoon,
	Dusk,
	Evening,
	Night,
	Count
};

inline constexpr int32 MurimDayParts = static_cast<int32>(EMurimDayPart::Count);
/** The hour at which each part begins. 24 is the midnight after. */
inline constexpr int32 MurimDayPartHours[MurimDayParts] = {5, 7, 11, 13, 18, 20, 24};

inline constexpr int32 MurimMostPlaceIdChars = 64;

/** Where one person spends their days, as place ids. */
struct MURIMCORE_API FMurimResidentRoutine
{
	int32 ResidentId = 0;
	FString Name;
	TArray<FString> Places[MurimDayParts]; // The habit first, then the alternatives
	FString Unreadable;                    // The first field that the file does not hold in a usable form
};

/** One part of a planned day. */
struct MURIMCORE_API FMurimResidentStop
{
	EMurimDayPart Part = EMurimDayPart::Dawn;
	int32 Option = 0;    // Into Places of that part, 0 is the habit
	int32 LeaveTick = 0; // When the person sets out for it, in ticks since midnight of the day lived
};

struct MURIMCORE_API FMurimResidentDay
{
	int64 Day = 0; // 0 is the first day of spring in year 1
	FMurimResidentStop Stops[MurimDayParts];
};

struct MURIMCORE_API FMurimResidentWhereabouts
{
	int64 Day = 0; // The day lived: until the person's own dawn it is still yesterday
	FMurimResidentStop Stop;
	FString PlaceId;
};
