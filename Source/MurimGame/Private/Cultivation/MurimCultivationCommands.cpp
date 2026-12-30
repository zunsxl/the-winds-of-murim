#include "CoreMinimal.h"

#if !UE_BUILD_SHIPPING

#include "Cultivation/MurimCultivationSubsystem.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"

namespace MurimCultivationCommands
{
const FString DefaultSlot = TEXT("Cultivation");

template <typename TValue> struct TNamed
{
	const TCHAR* Name;
	TValue Value;
};

constexpr TNamed<EMurimCultivationPath> PathNames[] = {{TEXT("body"), EMurimCultivationPath::Body},
                                                       {TEXT("essence"), EMurimCultivationPath::Essence},
                                                       {TEXT("soul"), EMurimCultivationPath::Soul}};

constexpr TNamed<EMurimDaoDepth> DepthNames[] = {{TEXT("glimpse"), EMurimDaoDepth::Glimpse},
                                                 {TEXT("understanding"), EMurimDaoDepth::Understanding},
                                                 {TEXT("embodiment"), EMurimDaoDepth::Embodiment},
                                                 {TEXT("domain"), EMurimDaoDepth::Domain},
                                                 {TEXT("unity"), EMurimDaoDepth::Unity}};

constexpr TNamed<EMurimTrialOutcome> OutcomeNames[] = {{TEXT("success"), EMurimTrialOutcome::Success},
                                                       {TEXT("failure"), EMurimTrialOutcome::Failure},
                                                       {TEXT("overstrain"), EMurimTrialOutcome::Overstrain}};

constexpr TNamed<EMurimCultivationActivity> ActivityNames[] = {
    {TEXT("combat"), EMurimCultivationActivity::Combat},
    {TEXT("lull"), EMurimCultivationActivity::Lull},
    {TEXT("rest"), EMurimCultivationActivity::Rest},
    {TEXT("circulation"), EMurimCultivationActivity::Circulation},
    {TEXT("seclusion"), EMurimCultivationActivity::Seclusion},
    {TEXT("rehabilitation"), EMurimCultivationActivity::Rehabilitation}};

constexpr TNamed<EMurimCultivationSurroundings> SurroundingsNames[] = {
    {TEXT("ordinary"), EMurimCultivationSurroundings::Ordinary},
    {TEXT("favorable"), EMurimCultivationSurroundings::Favorable}};

template <typename TValue, int32 Count>
bool ParseName(const FString& Word, const TNamed<TValue> (&Names)[Count], TValue& OutValue)
{
	for (const TNamed<TValue>& Named : Names)
	{
		if (FCString::Stricmp(*Word, Named.Name) == 0)
		{
			OutValue = Named.Value;
			return true;
		}
	}
	return false;
}

template <typename TValue, int32 Count>
const TCHAR* GetName(TValue Value, const TNamed<TValue> (&Names)[Count], const TCHAR* Otherwise)
{
	for (const TNamed<TValue>& Named : Names)
	{
		if (Named.Value == Value)
		{
			return Named.Name;
		}
	}
	return Otherwise;
}

const TCHAR* GetDepthName(EMurimDaoDepth Depth)
{
	return GetName(Depth, DepthNames, TEXT("none"));
}

/** Reading stops at the first odd character, so 12x and 1.5 would pass without the comparison. */
template <typename TWhole> bool ParseWhole(const FString& Word, TWhole& OutNumber)
{
	return LexTryParseString(OutNumber, *Word) && LexToString(OutNumber) == Word;
}

/** Plain decimals only. IsNumeric lets a lone sign or point through. */
bool ParseDecimal(const FString& Word, double& OutNumber)
{
	const bool bHasDigit = Word.GetCharArray().ContainsByPredicate([](TCHAR Letter) { return FChar::IsDigit(Letter); });
	return bHasDigit && Word.IsNumeric() && LexTryParseString(OutNumber, *Word);
}

/** No realm follows this one, so its preview names no gate and no trial can begin. */
bool IsInLastRealm(FMurimCultivationRank Rank)
{
	return Rank.GetRealm() == MurimCultivation::RealmCount;
}

void PrintPath(const FMurimCultivationModel& Model, EMurimCultivationPath Path, FOutputDevice& Output)
{
	const FMurimCultivationRank Rank = Model.GetRank(Path);
	const FMurimBreakthroughPreview Preview = Model.PreviewBreakthrough(Path);
	const FString Stage =
	    Rank.IsTrained()
	        ? FString::Printf(TEXT(" %s, realm %d"), MurimCultivation::GetStageName(Rank.GetStage()), Rank.GetRealm())
	        : FString();
	const FString NextStep =
	    Rank.IsSummit() ? FString(TEXT("The path is complete."))
	                    : FString::Printf(TEXT("Next step lacks %d sessions."), Model.GetRemainingSessions(Path));
	Output.Logf(TEXT("%s: %s%s. %s"), MurimCultivation::GetPathName(Path),
	            MurimCultivation::GetRealmName(Path, Rank.GetRealm()), *Stage, *NextStep);
	if (IsInLastRealm(Rank))
	{
		Output.Logf(TEXT("  No gate is left. Shown %s."), GetDepthName(Preview.DemonstratedDepth));
	}
	else
	{
		Output.Logf(TEXT("  Gate of realm %d: needs %s, shown %s. Trial under way: %d."),
		            Preview.Destination.GetRealm(), GetDepthName(Preview.RequiredDepth),
		            GetDepthName(Preview.DemonstratedDepth), Model.GetActiveTrial(Path));
	}
	Output.Logf(TEXT("  Reserve: %.2f of %.2f. Drain: %.2f an hour. Injury: %.2f hours left."), Model.GetReserve(Path),
	            Model.GetReserveCapacity(Path), Model.GetDrainPerHour(Path), Model.GetInjuryHoursLeft(Path));
}

void PrintMissing(const FMurimCultivationModel& Model, EMurimCultivationPath Path, FOutputDevice& Output)
{
	if (IsInLastRealm(Model.GetRank(Path)))
	{
		Output.Logf(TEXT("Realm %d is the last. No breakthrough is left on this path."), MurimCultivation::RealmCount);
		return;
	}
	const FMurimBreakthroughPreview Preview = Model.PreviewBreakthrough(Path);
	const TPair<bool, FString> Needs[] = {
	    {!Preview.bAtThreshold, TEXT("the threshold of a new realm")},
	    {Preview.bTrialActive, TEXT("the end of the trial under way")},
	    {Preview.bTrialsSpent,
	     FString::Printf(TEXT("a trial within the limit of %d for each path"), MurimCultivation::MaxTrials)},
	    {Preview.bInjured, FString::Printf(TEXT("%.2f hours of rehabilitation"), Model.GetInjuryHoursLeft(Path))},
	    {Preview.DemonstratedDepth < Preview.RequiredDepth,
	     FString::Printf(TEXT("a demonstration of %s"), GetDepthName(Preview.RequiredDepth))},
	    {Preview.MissingSessions > 0, FString::Printf(TEXT("%d sessions"), Preview.MissingSessions)}};
	for (const TPair<bool, FString>& Need : Needs)
	{
		if (Need.Key)
		{
			Output.Logf(TEXT("Missing: %s."), *Need.Value);
		}
	}
}

// Each command returns false, before it changes anything, if its arguments cannot be read.
using FCommand = bool (*)(UMurimCultivationSubsystem&, const TArray<FString>&, FOutputDevice&);

bool Show(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	if (!Args.IsEmpty())
	{
		return false;
	}
	for (const TNamed<EMurimCultivationPath>& Named : PathNames)
	{
		PrintPath(Cultivation.GetModel(), Named.Value, Output);
	}
	return true;
}

bool Train(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	int32 Sessions = 0;
	if (Args.Num() != 2 || !ParseName(Args[0], PathNames, Path) || !ParseWhole(Args[1], Sessions))
	{
		return false;
	}
	Output.Logf(TEXT("Used %d sessions."), Cultivation.GetModel().Train(Path, Sessions));
	PrintPath(Cultivation.GetModel(), Path, Output);
	return true;
}

bool Prove(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	EMurimDaoDepth Depth = EMurimDaoDepth::None;
	if (Args.Num() != 2 || !ParseName(Args[0], PathNames, Path) || !ParseName(Args[1], DepthNames, Depth))
	{
		return false;
	}
	Cultivation.GetModel().RecordDemonstration(Path, Depth);
	PrintPath(Cultivation.GetModel(), Path, Output);
	return true;
}

bool Begin(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	if (Args.Num() != 1 || !ParseName(Args[0], PathNames, Path))
	{
		return false;
	}
	if (const int32 Trial = Cultivation.GetModel().BeginBreakthrough(Path))
	{
		Output.Logf(TEXT("Trial %d has begun."), Trial);
	}
	else
	{
		PrintMissing(Cultivation.GetModel(), Path, Output);
	}
	return true;
}

bool Resolve(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	EMurimTrialOutcome Outcome = EMurimTrialOutcome::Failure;
	if (Args.Num() != 2 || !ParseName(Args[0], PathNames, Path) || !ParseName(Args[1], OutcomeNames, Outcome))
	{
		return false;
	}
	FMurimCultivationModel& Model = Cultivation.GetModel();
	const bool bResolved = Model.ResolveBreakthrough(Path, Model.GetActiveTrial(Path), Outcome);
	Output.Log(bResolved ? TEXT("The trial has ended.") : TEXT("No trial is under way on this path."));
	PrintPath(Model, Path, Output);
	return true;
}

bool Activity(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationActivity Chosen = EMurimCultivationActivity::Lull;
	EMurimCultivationPath Treated = EMurimCultivationPath::Body;
	if (Args.IsEmpty() || !ParseName(Args[0], ActivityNames, Chosen))
	{
		return false;
	}
	const bool bTreats = Chosen == EMurimCultivationActivity::Rehabilitation;
	if (Args.Num() != (bTreats ? 2 : 1) || (bTreats && !ParseName(Args[1], PathNames, Treated)))
	{
		return false;
	}
	Cultivation.SetActivity(Chosen, Treated);
	Output.Logf(TEXT("Activity: %s."), *FString::Join(Args, TEXT(" ")));
	return true;
}

bool Surroundings(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationSurroundings Chosen = EMurimCultivationSurroundings::Ordinary;
	if (Args.Num() != 1 || !ParseName(Args[0], SurroundingsNames, Chosen))
	{
		return false;
	}
	Cultivation.SetSurroundings(Chosen);
	Output.Logf(TEXT("Surroundings: %s."), GetName(Chosen, SurroundingsNames, TEXT("")));
	return true;
}

bool Spend(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	double Amount = 0.0;
	if (Args.Num() != 2 || !ParseName(Args[0], PathNames, Path) || !ParseDecimal(Args[1], Amount))
	{
		return false;
	}
	Output.Log(Cultivation.GetModel().TrySpend(Path, Amount) ? TEXT("Spent.")
	                                                         : TEXT("The reserve cannot pay for that."));
	PrintPath(Cultivation.GetModel(), Path, Output);
	return true;
}

bool Sustain(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	double DrainPerSecond = 0.0;
	if (Args.Num() != 2 || !ParseName(Args[0], PathNames, Path) || !ParseDecimal(Args[1], DrainPerSecond))
	{
		return false;
	}
	if (const int64 Art = Cultivation.BeginSustainedArtPerSecond(Path, DrainPerSecond))
	{
		Output.Logf(TEXT("Art %lld is held."), Art);
	}
	else
	{
		Output.Log(TEXT("The art cannot begin."));
	}
	PrintPath(Cultivation.GetModel(), Path, Output);
	return true;
}

bool Release(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	int64 Art = 0;
	if (Args.Num() != 1 || !ParseWhole(Args[0], Art))
	{
		return false;
	}
	Output.Log(Cultivation.GetModel().ReleaseSustainedArt(Art) ? TEXT("The art has ended.")
	                                                           : TEXT("No art with that number is held."));
	return true;
}

bool Save(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	if (Args.Num() > 1)
	{
		return false;
	}
	Output.Log(Cultivation.SaveToSlot(Args.IsEmpty() ? DefaultSlot : Args[0]) ? TEXT("Cultivation saved.")
	                                                                          : TEXT("Cultivation was not saved."));
	return true;
}

bool Load(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	if (Args.Num() > 1)
	{
		return false;
	}
	Output.Log(Cultivation.LoadFromSlot(Args.IsEmpty() ? DefaultSlot : Args[0])
	               ? TEXT("Cultivation loaded.")
	               : TEXT("No usable save. Nothing has changed."));
	return true;
}

FConsoleCommandWithWorldArgsAndOutputDeviceDelegate Bind(FCommand Command, const TCHAR* Usage)
{
	return FConsoleCommandWithWorldArgsAndOutputDeviceDelegate::CreateLambda(
	    [Command, Usage](const TArray<FString>& Args, UWorld* World, FOutputDevice& Output)
	    {
		    UMurimCultivationSubsystem* Cultivation = UWorld::GetSubsystem<UMurimCultivationSubsystem>(World);
		    if (!Cultivation)
		    {
			    Output.Log(TEXT("Cultivation needs a running game."));
		    }
		    else if (!Command(*Cultivation, Args, Output))
		    {
			    Output.Logf(TEXT("Usage: Murim.Cultivation.%s"), Usage);
		    }
	    });
}

const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    ShowCommand(TEXT("Murim.Cultivation.Show"),
                TEXT("Prints rank, next step, gate, reserve, drain and injury of each path (non-Shipping only)."),
                Bind(&Show, TEXT("Show")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    TrainCommand(TEXT("Murim.Cultivation.Train"), TEXT("Offers training and prints what was used (non-Shipping only)."),
                 Bind(&Train, TEXT("Train <body|essence|soul> <sessions>")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    ProveCommand(TEXT("Murim.Cultivation.Prove"), TEXT("Records a demonstration on a path (non-Shipping only)."),
                 Bind(&Prove, TEXT("Prove <body|essence|soul> <glimpse|understanding|embodiment|domain|unity>")),
                 ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    BeginCommand(TEXT("Murim.Cultivation.Begin"),
                 TEXT("Begins the trial, or prints what is missing (non-Shipping only)."),
                 Bind(&Begin, TEXT("Begin <body|essence|soul>")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    ResolveCommand(TEXT("Murim.Cultivation.Resolve"), TEXT("Ends the trial under way (non-Shipping only)."),
                   Bind(&Resolve, TEXT("Resolve <body|essence|soul> <success|failure|overstrain>")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice ActivityCommand(
    TEXT("Murim.Cultivation.Activity"), TEXT("Sets what the cultivator does while time passes (non-Shipping only)."),
    Bind(&Activity, TEXT("Activity <combat|lull|rest|circulation|seclusion>, or rehabilitation <body|essence|soul>")),
    ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    SurroundingsCommand(TEXT("Murim.Cultivation.Surroundings"),
                        TEXT("Sets how well the place supports circulation (non-Shipping only)."),
                        Bind(&Surroundings, TEXT("Surroundings <ordinary|favorable>")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    SpendCommand(TEXT("Murim.Cultivation.Spend"), TEXT("Spends once from a reserve (non-Shipping only)."),
                 Bind(&Spend, TEXT("Spend <body|essence|soul> <amount>")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    SustainCommand(TEXT("Murim.Cultivation.Sustain"),
                   TEXT("Begins an art that drains a reserve and prints its number (non-Shipping only)."),
                   Bind(&Sustain, TEXT("Sustain <body|essence|soul> <drain per second>")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice ReleaseCommand(TEXT("Murim.Cultivation.Release"),
                                                                     TEXT("Releases a held art (non-Shipping only)."),
                                                                     Bind(&Release, TEXT("Release <number>")),
                                                                     ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice SaveCommand(TEXT("Murim.Cultivation.Save"),
                                                                  TEXT("Saves the three paths (non-Shipping only)."),
                                                                  Bind(&Save, TEXT("Save [slot]")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice LoadCommand(TEXT("Murim.Cultivation.Load"),
                                                                  TEXT("Loads the three paths (non-Shipping only)."),
                                                                  Bind(&Load, TEXT("Load [slot]")), ECVF_Cheat);
} // namespace MurimCultivationCommands

#endif // !UE_BUILD_SHIPPING
