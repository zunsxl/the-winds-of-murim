#pragma once

#include "Core/MurimTimeWeatherSubsystem.h"
#include "CoreMinimal.h"
#include "Cultivation/MurimCultivationSaveGame.h"
#include "Cultivation/MurimCultivationSubsystem.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Guid.h"
#include "Misc/Paths.h"
#include "Misc/StringOutputDevice.h"
#include "MurimCultivationModel.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"

/** What the engine tests of the cultivation paths and of their methods share. */
namespace MurimCultivationRuntimeTest
{
constexpr EAutomationTestFlags CultFlags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                           EAutomationTestFlags::CommandletContext |
                                           EAutomationTestFlags::ProductFilter;

using ECultPath = EMurimCultivationPath;
using ECultDoing = EMurimCultivationActivity;
using ECultPlace = EMurimCultivationSurroundings;

constexpr double CultTicksPerHour = 43200.0 / 24.0;
constexpr double CultNear = 1e-6;
constexpr int32 CultSession = MurimCultivation::EffortPerSession; // the effort of an ordinary session
constexpr ECultPath CultPaths[] = {ECultPath::Body, ECultPath::Essence, ECultPath::Soul};

/** The refusals below may log. Those lines are not what is judged. */
inline void AllowRefusalLogs(FAutomationTestBase& Test)
{
	for (const TCHAR* Line : {TEXT("falling back to compiled defaults"), TEXT("Failed to read file"),
	                          TEXT("Failed to find object"), TEXT("Failed loading tagged")})
	{
		Test.AddExpectedMessagePlain(Line, ELogVerbosity::Warning, EAutomationExpectedMessageFlags::Contains, -1);
	}
}

/** A world with a running clock and nothing else. */
struct FCultRig
{
	FMurimScopedTestWorld Scope;
	UMurimTimeWeatherSubsystem* Clock = nullptr;
	UMurimCultivationSubsystem* Paths = nullptr;

	FCultRig() : Scope(true)
	{
		if (Scope.World)
		{
			Clock = Scope.World->GetSubsystem<UMurimTimeWeatherSubsystem>();
			Paths = Scope.World->GetSubsystem<UMurimCultivationSubsystem>();
		}
		if (Clock)
		{
			Clock->StartNewSession();
		}
	}
	bool IsReady(FAutomationTestBase& Test) const
	{
		return Test.TestTrue(TEXT("World, clock and paths exist"), Clock && Paths);
	}
	FMurimCultivationModel& Model() const
	{
		return Paths->GetModel();
	}
	double Reserve(ECultPath Path) const
	{
		return Paths->GetModel().GetReserve(Path);
	}
	void PassHours(int32 Hours) const
	{
		for (; Hours > 0; Hours -= 24)
		{
			Clock->ExecutePassTime(EMurimPassTimePreset::CustomHours, FMath::Min(Hours, 24));
		}
	}
	void PassTicks(uint64 Ticks) const
	{
		Clock->AdvanceTimeTicks(Ticks);
	}
	/** Real frames of a tenth of a second, as in play. */
	void Play(int32 Frames) const
	{
		for (int32 Frame = 0; Frame < Frames; ++Frame)
		{
			Clock->Tick(0.1f);
		}
	}
	double HoursOnClock() const
	{
		return static_cast<double>(Clock->GetClockModel().GetTotalTicks()) / CultTicksPerHour;
	}
};

/** The three Common Orthodox methods, one for each path. A session under them is worth exactly 1. */
inline bool CultTakeUpMethods(FMurimCultivationModel& Model)
{
	bool bPracticed = true;
	for (const EMurimCultivationMethod Method :
	     {EMurimCultivationMethod::RiverPoleLoadBreath, EMurimCultivationMethod::LanternSteadyingCurrent,
	      EMurimCultivationMethod::BellThroughMarketListening})
	{
		Model.LearnMethod(Method);
		bPracticed &= Model.BeginSwitch(Method);
	}
	return bPracticed;
}

/** Trains one path to a rank through the public rules, with a success at every trial. The path needs a method. */
inline bool CultClimb(FMurimCultivationModel& Model, ECultPath Path, int32 Stages)
{
	while (Model.GetRank(Path).StagesEntered < Stages)
	{
		const int32 Before = Model.GetRank(Path).StagesEntered;
		const bool bTrial = Model.GetRank(Path).IsAtThreshold();
		Model.Train(Path, Model.GetRemainingSessions(Path));
		if (bTrial)
		{
			Model.RecordDemonstration(Path, Model.PreviewBreakthrough(Path).RequiredDepth);
			const int32 Trial = Model.BeginBreakthrough(Path);
			if (Trial == 0 || !Model.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Success))
			{
				return false;
			}
		}
		if (Model.GetRank(Path).StagesEntered != Before + 1)
		{
			return false;
		}
	}
	return true;
}

inline bool CultOverstrain(FMurimCultivationModel& Model, ECultPath Path)
{
	Model.Train(Path, Model.GetRemainingSessions(Path));
	const int32 Trial = Model.BeginBreakthrough(Path);
	return Trial != 0 && Model.ResolveBreakthrough(Path, Trial, EMurimTrialOutcome::Overstrain) &&
	       Model.IsInjured(Path);
}

inline void CultDrain(FMurimCultivationModel& Model)
{
	for (const ECultPath Path : CultPaths)
	{
		Model.TrySpend(Path, Model.GetReserve(Path));
	}
}

/** Early 1 on every path with every reserve empty. */
inline bool CultStartEmpty(FAutomationTestBase& Test, const FCultRig& Rig)
{
	Rig.Paths->StartNewSession();
	FMurimCultivationModel& Model = Rig.Model();
	bool bReady = CultTakeUpMethods(Model);
	for (const ECultPath Path : CultPaths)
	{
		bReady &= CultClimb(Model, Path, 1);
	}
	CultDrain(Model);
	for (const ECultPath Path : CultPaths)
	{
		bReady &= Model.GetReserve(Path) == 0.0;
	}
	return Test.TestTrue(TEXT("Early 1 on every path with empty reserves"), bReady);
}

/** Early 1 on every path with every reserve full. */
inline bool CultStartFull(FAutomationTestBase& Test, const FCultRig& Rig)
{
	Rig.Paths->StartNewSession();
	bool bReady = CultTakeUpMethods(Rig.Model());
	for (const ECultPath Path : CultPaths)
	{
		bReady &= CultClimb(Rig.Model(), Path, 1) && Rig.Reserve(Path) == 100.0;
	}
	return Test.TestTrue(TEXT("Early 1 on every path with full reserves"), bReady);
}

inline FString CultDescribe(const FMurimCultivationPathState& S)
{
	return FString::Printf(TEXT("{stage %d, effort %d, depth %d, reserve %.9f, injury %.9f, trials %d%s, method %d, "
	                            "attuning %d of %d, next %d or %d in %.9f, stagnation %.9f}"),
	                       S.StagesEntered, S.Effort, static_cast<int32>(S.DemonstratedDepth), S.Reserve,
	                       S.InjuryHoursLeft, S.TrialsBegun, S.bTrialActive ? TEXT(", under way") : TEXT(""),
	                       static_cast<int32>(S.Method), S.ReattunementLeft, S.ReattunementSpan,
	                       static_cast<int32>(S.NextMethod), static_cast<int32>(S.NextCatalyst), S.ChangeHoursLeft,
	                       S.Stagnation);
}

inline FString CultDescribe(const FMurimKnownMethod& M)
{
	return FString::Printf(TEXT("{%s%s, absorbed %d %d %d}"), M.bKnown ? TEXT("known") : TEXT("unknown"),
	                       M.bAttunedBefore ? TEXT(", attuned before") : TEXT(""), static_cast<int32>(M.Absorbed[0]),
	                       static_cast<int32>(M.Absorbed[1]), static_cast<int32>(M.Absorbed[2]));
}

inline FString CultDifference(const FMurimCultivationState& Actual, const FMurimCultivationState& Expected,
                              double Tolerance = 0.0)
{
	auto Near = [Tolerance](double A, double B) { return FMath::Abs(A - B) <= Tolerance; };
	FString Text;
	if (Actual.SchemaVersion != Expected.SchemaVersion)
	{
		Text += FString::Printf(TEXT(" schema %d not %d"), Actual.SchemaVersion, Expected.SchemaVersion);
	}
	for (const ECultPath Path : CultPaths)
	{
		const FMurimCultivationPathState& A = Actual.Paths[static_cast<int32>(Path)];
		const FMurimCultivationPathState& E = Expected.Paths[static_cast<int32>(Path)];
		const bool bSame = A.StagesEntered == E.StagesEntered && A.Effort == E.Effort &&
		                   A.DemonstratedDepth == E.DemonstratedDepth && Near(A.Reserve, E.Reserve) &&
		                   Near(A.InjuryHoursLeft, E.InjuryHoursLeft) && A.TrialsBegun == E.TrialsBegun &&
		                   A.bTrialActive == E.bTrialActive && A.Method == E.Method &&
		                   A.ReattunementLeft == E.ReattunementLeft && A.ReattunementSpan == E.ReattunementSpan &&
		                   A.NextMethod == E.NextMethod && A.NextCatalyst == E.NextCatalyst &&
		                   Near(A.ChangeHoursLeft, E.ChangeHoursLeft) && Near(A.Stagnation, E.Stagnation);
		if (!bSame)
		{
			Text += FString::Printf(TEXT(" path %d is %s, not %s"), static_cast<int32>(Path), *CultDescribe(A),
			                        *CultDescribe(E));
		}
	}
	for (int32 Index = 0; Index < MurimCultivation::MethodCount; ++Index)
	{
		const FMurimKnownMethod& A = Actual.Methods[Index];
		const FMurimKnownMethod& E = Expected.Methods[Index];
		if (!(A == E))
		{
			Text += FString::Printf(TEXT(" method %d is %s, not %s"), Index + 1, *CultDescribe(A), *CultDescribe(E));
		}
	}
	for (int32 Index = 0; Index < MurimCultivation::CatalystCount; ++Index)
	{
		if (Actual.bCatalystsMet[Index] != Expected.bCatalystsMet[Index])
		{
			Text += FString::Printf(TEXT(" catalyst %d is %s"), Index + 1,
			                        Actual.bCatalystsMet[Index] ? TEXT("met") : TEXT("not met"));
		}
	}
	if (!Near(Actual.DaoHeart, Expected.DaoHeart))
	{
		Text += FString::Printf(TEXT(" Dao Heart %.9f not %.9f"), Actual.DaoHeart, Expected.DaoHeart);
	}
	return Text;
}

inline bool CultSame(FAutomationTestBase& Test, const FString& What, const FMurimCultivationState& Actual,
                     const FMurimCultivationState& Expected, double Tolerance = 0.0)
{
	const FString Difference = CultDifference(Actual, Expected, Tolerance);
	return Test.TestTrue(Difference.IsEmpty() ? What : What + TEXT(":") + Difference, Difference.IsEmpty());
}

// --------------------------------------------------------------------------------------------------------------- Saves

/** A save slot of our own that is gone when the test ends, however it ends. */
struct FCultSlot
{
	FString Name = TEXT("CultivationTest_") + FGuid::NewGuid().ToString();

	FCultSlot() = default;
	~FCultSlot()
	{
		Remove();
	}
	FCultSlot(const FCultSlot&) = delete;
	FCultSlot& operator=(const FCultSlot&) = delete;

	void Remove() const
	{
		if (UGameplayStatics::DoesSaveGameExist(Name, 0))
		{
			UGameplayStatics::DeleteGameInSlot(Name, 0);
		}
	}
	/** A sealed file, as the game writes it. */
	bool Put(const FMurimCultivationState& State) const
	{
		UMurimCultivationSaveGame* Save = NewObject<UMurimCultivationSaveGame>();
		Save->Write(State);
		return Save->WriteToSlot(Name);
	}
	/** Any bytes at all, none included, which the engine's own function would not write. */
	bool PutBytes(const TArray<uint8>& Data) const
	{
		return Data.IsEmpty()
		           ? FFileHelper::SaveArrayToFile(
		                 Data, *FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("SaveGames"), Name + TEXT(".sav")))
		           : UGameplayStatics::SaveDataToSlot(Data, Name, 0);
	}
};

/** A state that play can reach: Peak 1 ready for its trial, Mid 4 halfway through a step, and a trial under way. */
inline FMurimCultivationState CultPossibleState()
{
	FMurimCultivationModel Beginner;
	CultTakeUpMethods(Beginner);
	FMurimCultivationState State = Beginner.GetState();
	FMurimCultivationPathState& Body = State.Paths[0];
	Body.StagesEntered = 4;
	Body.Effort = 10 * CultSession;
	Body.Reserve = 50.0;
	Body.TrialsBegun = 1;
	FMurimCultivationPathState& Essence = State.Paths[1];
	Essence.StagesEntered = 14;
	Essence.Effort = 3 * CultSession;
	Essence.DemonstratedDepth = EMurimDaoDepth::Understanding;
	Essence.Reserve = 500.5;
	Essence.TrialsBegun = 4;
	FMurimCultivationPathState& Soul = State.Paths[2];
	Soul.StagesEntered = 4;
	Soul.Effort = 10 * CultSession;
	Soul.DemonstratedDepth = EMurimDaoDepth::Glimpse;
	Soul.Reserve = 25.0;
	Soul.TrialsBegun = 2;
	Soul.bTrialActive = true;
	return State;
}

/** Progress worth losing: Mid 1, Early 1 and an injured Peak 1 under treatment. */
inline bool CultSetPresent(FAutomationTestBase& Test, const FCultRig& Rig)
{
	Rig.Paths->StartNewSession();
	FMurimCultivationModel& Model = Rig.Model();
	const bool bReady = CultTakeUpMethods(Model) && CultClimb(Model, ECultPath::Body, 2) &&
	                    CultClimb(Model, ECultPath::Essence, 1) && CultClimb(Model, ECultPath::Soul, 4) &&
	                    CultOverstrain(Model, ECultPath::Soul);
	Model.TrySpend(ECultPath::Essence, 40.0);
	Rig.Paths->SetActivity(ECultDoing::Rehabilitation, ECultPath::Soul);
	return Test.TestTrue(TEXT("There is present progress to keep"), bReady);
}

inline void CultExpectRefusedLoad(FAutomationTestBase& Test, const FCultRig& Rig, const FString& Slot,
                                  const FString& What)
{
	const FMurimCultivationState Before = Rig.Model().GetState();
	const ECultDoing Doing = Rig.Paths->GetActivity();
	Test.TestFalse(What + TEXT(" is refused"), Rig.Paths->LoadFromSlot(Slot));
	CultSame(Test, What + TEXT(" leaves the present progress"), Rig.Model().GetState(), Before);
	Test.TestTrue(What + TEXT(" leaves the present activity"), Rig.Paths->GetActivity() == Doing);
}

// ------------------------------------------------------------------------------------------------------------ Commands

inline FString CultRun(FAutomationTestBase& Test, const FCultRig& Rig, const FString& Rest)
{
	FStringOutputDevice Printed;
	Printed.SetAutoEmitLineTerminator(true);
	const FString Line = TEXT("Murim.Cultivation.") + Rest;
	Test.TestTrue(Line + TEXT(" is a command"),
	              IConsoleManager::Get().ProcessUserConsoleInput(*Line, Printed, Rig.Scope.World));
	return FString(*Printed);
}

// The specs fix what the commands print and not the wording. These helpers look for a value beside any fair label.

using FCultWords = TArray<const TCHAR*>;

/** Where the first of these words stands, in any letter case, or INDEX_NONE. */
inline int32 CultFindWord(const FString& Text, const FCultWords& Words)
{
	int32 First = INDEX_NONE;
	for (const TCHAR* Word : Words)
	{
		const int32 At = Text.Find(Word, ESearchCase::IgnoreCase);
		if (At != INDEX_NONE && (First == INDEX_NONE || At < First))
		{
			First = At;
		}
	}
	return First;
}

inline bool CultSays(const FString& Text, const FCultWords& Words)
{
	return CultFindWord(Text, Words) != INDEX_NONE;
}

/** Where this number stands with one of the words close to it, or INDEX_NONE. Reads 5381.7 and 5,382 as one number. */
inline int32 CultFindNumber(const FString& Text, double Value, const FCultWords& Words, double Tolerance = 0.01)
{
	constexpr int32 Reach = 40;
	for (int32 At = 0; At < Text.Len(); ++At)
	{
		if (!FChar::IsDigit(Text[At]))
		{
			continue;
		}
		FString Digits;
		int32 End = At;
		for (; End < Text.Len(); ++End)
		{
			const bool bDigitNext = End + 1 < Text.Len() && FChar::IsDigit(Text[End + 1]);
			const bool bGroupNext =
			    bDigitNext && End + 3 < Text.Len() && FChar::IsDigit(Text[End + 2]) && FChar::IsDigit(Text[End + 3]);
			if (FChar::IsDigit(Text[End]) || (Text[End] == TEXT('.') && bDigitNext))
			{
				Digits.AppendChar(Text[End]);
			}
			else if (Text[End] != TEXT(',') || !bGroupNext)
			{
				break;
			}
		}
		const int32 From = FMath::Max(0, At - Reach);
		if (FMath::Abs(FCString::Atod(*Digits) - Value) <= Tolerance &&
		    CultSays(Text.Mid(From, End + Reach - From), Words))
		{
			return At;
		}
		At = End;
	}
	return INDEX_NONE;
}

/** The lines of one path: from the first that begins with its name to the first that begins with another. */
inline FString CultSection(const FString& Text, ECultPath Path)
{
	TArray<FString> Lines;
	Text.ParseIntoArrayLines(Lines);
	int32 Starts[3];
	for (const ECultPath Each : CultPaths)
	{
		const TCHAR* Name = MurimCultivation::GetPathName(Each);
		Starts[static_cast<int32>(Each)] =
		    Lines.IndexOfByPredicate([Name](const FString& Line) { return Line.TrimStart().StartsWith(Name); });
	}
	const int32 Start = Starts[static_cast<int32>(Path)];
	if (Start == INDEX_NONE)
	{
		return FString();
	}
	int32 End = Lines.Num();
	for (const int32 Other : Starts)
	{
		if (Other > Start)
		{
			End = FMath::Min(End, Other);
		}
	}
	FString Section;
	for (int32 Index = Start; Index < End; ++Index)
	{
		Section += Lines[Index] + TEXT("\n");
	}
	return Section;
}

/** What was printed, one line to a line, whatever ends the lines. */
inline FString CultLines(const FString& Printed)
{
	TArray<FString> Lines;
	Printed.ParseIntoArrayLines(Lines);
	return FString::Join(Lines, TEXT("\n"));
}

/** For the commands whose wording is fixed: exactly these lines and no more. */
inline bool CultPrints(FAutomationTestBase& Test, const FString& What, const FString& Printed, const FString& Expected)
{
	const FString Actual = CultLines(Printed);
	const bool bSame = Actual.Equals(Expected, ESearchCase::CaseSensitive);
	return Test.TestTrue(bSame ? What : What + TEXT(" prints:\n") + Actual + TEXT("\nand not:\n") + Expected, bSame);
}
} // namespace MurimCultivationRuntimeTest
