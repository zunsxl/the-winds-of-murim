#include "Residents/MurimRoutineData.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Misc/Paths.h"
#include "MurimResidentRoutineValidator.h"
#include "Residents/MurimResidentJson.h"

namespace
{
constexpr int32 Districts = 6;
const TCHAR* const DayFields[MurimDayParts] = {TEXT("dawn"), TEXT("morning"), TEXT("midday"), TEXT("afternoon"),
                                               TEXT("dusk"), TEXT("evening"), TEXT("night")};

/** A row as it is written, and what comes of it. */
struct FRoutineRow
{
	FMurimResidentRoutine Routine;
	FString Household;
	FString Bed;
	FString Post; // The room, or the workplace outdoors
	TArray<FString> Entries[MurimDayParts];
	TArray<FString> Dropped; // One line for each entry that leads nowhere
	FString Refusal;         // Why this person has no day, empty as long as they have one
};

/** Others go there too, so an id that the validator would refuse must not reach them. */
bool ReadPlaceId(const FJsonObject& From, const TCHAR* Field, FString& Out)
{
	return MurimResidentJson::ReadString(From, Field, Out) && !Out.IsEmpty() && Out.Len() <= MurimMostPlaceIdChars;
}

/** Reads all it can, so that the validator can say who it was and which field is broken. */
FRoutineRow ReadRoutineRow(const FJsonObject& From)
{
	FRoutineRow Out;
	FMurimResidentRoutine& Routine = Out.Routine;
	const auto Need = [&Routine](bool bRead, const TCHAR* Field)
	{
		if (!bRead && Routine.Unreadable.IsEmpty())
		{
			Routine.Unreadable = Field;
		}
	};
	FString Workplace;
	Need(MurimResidentJson::ReadWhole(From, TEXT("id"), Routine.ResidentId), TEXT("id"));
	Need(MurimResidentJson::ReadString(From, TEXT("name"), Routine.Name), TEXT("name"));
	Need(ReadPlaceId(From, TEXT("household"), Out.Household), TEXT("household"));
	Need(MurimResidentJson::ReadString(From, TEXT("bed"), Out.Bed), TEXT("bed"));
	Need(MurimResidentJson::ReadString(From, TEXT("workplace"), Workplace), TEXT("workplace"));
	Need(MurimResidentJson::ReadString(From, TEXT("room"), Out.Post), TEXT("room"));
	Out.Post = Out.Post.IsEmpty() ? Workplace : Out.Post;

	const TSharedPtr<FJsonObject>* Day = nullptr;
	const bool bDay = From.TryGetObjectField(TEXT("day"), Day);
	Need(bDay, TEXT("day"));
	for (int32 Part = 0; bDay && Part < MurimDayParts; ++Part)
	{
		Need(MurimResidentJson::ReadStrings(**Day, DayFields[Part], Out.Entries[Part]), DayFields[Part]);
	}
	Out.Refusal = Routine.Unreadable;
	return Out;
}

/** Adds the rows of one file, or says in one warning why the file as a whole is no good. */
bool ReadRows(const FString& Folder, const FString& File, TArray<TSharedPtr<FJsonValue>>& InOutRows)
{
	TSharedPtr<FJsonObject> Root;
	FString Fault;
	int32 Schema = 0;
	const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
	if (UMurimConfigFileLoader::LoadBoundedJsonFromDisk(Folder / File, File, Root, Fault))
	{
		if (!MurimResidentJson::ReadWhole(*Root, TEXT("schemaVersion"), Schema) || Schema != 1)
		{
			Fault = TEXT("invalid or missing schemaVersion");
		}
		else if (!Root->TryGetArrayField(TEXT("rows"), Rows) || !Rows || Rows->Num() > MurimResidentJson::MostRows)
		{
			Fault = TEXT("invalid or missing rows");
		}
	}
	if (!Fault.IsEmpty())
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Config '%s' failed validation (%s); no resident has a day."), *File,
		       *Fault);
		return false;
	}
	InOutRows.Append(*Rows);
	return true;
}

/** Where the entries that are not a person's own lead to. */
struct FKnownPlaces
{
	TMap<FString, const FRoutineRow*> Hosts; // By the entry of a visit to them. Whoever has no day is not one
	TSet<FString> Haunts;
};

TSet<FString> ReadHaunts(const TArray<TSharedPtr<FJsonValue>>& Rows)
{
	TSet<FString> Out;
	for (const TSharedPtr<FJsonValue>& Value : Rows)
	{
		const TSharedPtr<FJsonObject>* Object = nullptr;
		FString Id;
		if (Value.IsValid() && Value->TryGetObject(Object) && ReadPlaceId(**Object, TEXT("id"), Id))
		{
			Out.Add(Id);
		}
	}
	return Out;
}

FString VisitTo(const FRoutineRow& Row)
{
	return FString::Printf(TEXT("@%d"), Row.Routine.ResidentId);
}

/** The place id of an entry, empty if it leads nowhere. */
FString ResolvePlace(const FString& Entry, const FRoutineRow& Row, const FKnownPlaces& Known)
{
	if (Entry == TEXT("Bed"))
	{
		return Row.Bed;
	}
	if (Entry == TEXT("Home"))
	{
		return Row.Household;
	}
	if (Entry == TEXT("Work"))
	{
		return Row.Post;
	}
	if (Entry.StartsWith(TEXT("@")))
	{
		const FRoutineRow* const Host = Known.Hosts.FindRef(Entry);
		return Host ? Host->Household : FString();
	}
	const FString* const Haunt = Known.Haunts.Find(Entry);
	return Haunt ? *Haunt : FString();
}

/** Turns the entries into place ids and drops those that lead nowhere. Returns one line for each of them. */
TArray<FString> ResolvePlaces(FRoutineRow& Row, const FKnownPlaces& Known)
{
	FMurimResidentRoutine& Routine = Row.Routine;
	TArray<FString> Dropped;
	for (int32 Part = 0; Part < MurimDayParts && Routine.Unreadable.IsEmpty(); ++Part)
	{
		Routine.Places[Part].Reset();
		for (const FString& Entry : Row.Entries[Part])
		{
			const FString Place = ResolvePlace(Entry, Row, Known);
			if (!Place.IsEmpty())
			{
				Routine.Places[Part].Add(Place);
				continue;
			}
			Dropped.Add(FString::Printf(TEXT("%02d %s: %s, %s is %s and is dropped"), Routine.ResidentId, *Routine.Name,
			                            DayFields[Part], *Entry,
			                            Entry.StartsWith(TEXT("@")) ? TEXT("nobody") : TEXT("no place")));
		}
	}
	return Dropped;
}

/**
 * Whoever turns out to have no day cannot be visited, which can cost somebody else theirs. So this starts again from
 * the entries until nobody else is refused. It ends, because whoever is refused stays so.
 */
void SettleDays(TArray<FRoutineRow>& Rows, FKnownPlaces& Known, const FMurimClockConfig& Clock)
{
	for (bool bSettled = false; !bSettled;)
	{
		Known.Hosts.Reset();
		for (const FRoutineRow& Row : Rows)
		{
			// The first one counts, as in the validator
			const FString Visit = VisitTo(Row);
			if (Row.Refusal.IsEmpty() && !Known.Hosts.Contains(Visit))
			{
				Known.Hosts.Add(Visit, &Row);
			}
		}
		bSettled = true;
		for (FRoutineRow& Row : Rows)
		{
			TArray<FString> Dropped = ResolvePlaces(Row, Known);
			FString Fault;
			const bool bValid = MurimResidentRoutineValidator::IsValidRoutine(Row.Routine, Clock, Fault);
			if (bValid && !Row.Refusal.IsEmpty())
			{
				continue; // Two people of one household who visit each other. The first reason still holds
			}
			bSettled &= bValid || !Row.Refusal.IsEmpty();
			Row.Dropped = MoveTemp(Dropped);
			Row.Refusal = Fault;
		}
	}
}

/** One line for each entry that was dropped. */
TArray<FString> ListDropped(const TArray<FRoutineRow>& Rows, const FKnownPlaces& Known)
{
	TArray<FString> Out;
	for (const FRoutineRow& Row : Rows)
	{
		// Of a sound row whose number is taken, the validator only says that it is listed twice
		if (!Row.Refusal.IsEmpty() || Known.Hosts.FindRef(VisitTo(Row)) == &Row)
		{
			for (const FString& Dropped : Row.Dropped)
			{
				Out.AddUnique(Dropped);
			}
		}
	}
	return Out;
}
} // namespace

bool FMurimRoutineData::Load(TArray<FMurimResidentRoutine>& OutRoutines, const FMurimClockConfig& Clock,
                             const FString& OverrideFolder)
{
	OutRoutines.Reset();
	FString ClockFault;
	if (!MurimResidentRoutineValidator::IsValidClock(Clock, ClockFault))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Config '%s': no resident has a day. %s"), MurimDataFiles::PopulationFolder,
		       *ClockFault);
		return false;
	}
	const FString Folder = OverrideFolder.IsEmpty()
	                           ? UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::PopulationFolder)
	                           : OverrideFolder;
	TArray<TSharedPtr<FJsonValue>> ResidentRows;
	TArray<TSharedPtr<FJsonValue>> HauntRows;
	for (int32 District = 1; District <= Districts; ++District)
	{
		if (!ReadRows(Folder, FString::Printf(TEXT("Residents_D%d.json"), District), ResidentRows))
		{
			return false;
		}
	}
	if (!ReadRows(Folder, TEXT("Haunts.json"), HauntRows))
	{
		return false;
	}

	FKnownPlaces Known;
	Known.Haunts = ReadHaunts(HauntRows);
	TArray<FRoutineRow> Rows;
	for (const TSharedPtr<FJsonValue>& Value : ResidentRows)
	{
		const TSharedPtr<FJsonObject>* Object = nullptr;
		const bool bObject = Value.IsValid() && Value->TryGetObject(Object);
		Rows.Add(ReadRoutineRow(bObject ? **Object : FJsonObject()));
	}
	SettleDays(Rows, Known, Clock);

	TArray<FString> Warnings = ListDropped(Rows, Known);
	if (Rows.IsEmpty())
	{
		Warnings.Add(TEXT("the files hold no rows"));
	}
	for (FRoutineRow& Row : Rows)
	{
		Row.Routine.Unreadable = Row.Refusal;
		OutRoutines.Add(MoveTemp(Row.Routine));
	}
	const FMurimConfigValidationResult Checked = MurimResidentRoutineValidator::ValidateRoutines(OutRoutines, Clock);
	Warnings.Append(Checked.Warnings);
	if (!Warnings.IsEmpty())
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Config '%s': %d of %d residents have a day. %s"),
		       MurimDataFiles::PopulationFolder, OutRoutines.Num(), Rows.Num(), *FString::Join(Warnings, TEXT("; ")));
	}
	return Checked.bValid;
}
