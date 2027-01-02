#include "MurimAnimKeysLibrary.h"

#include "Algo/BinarySearch.h"
#include "Animation/AnimData/IAnimationDataModel.h"
#include "Animation/AnimSequence.h"
#include "Channels/MovieSceneFloatChannel.h"
#include "MovieScene.h"
#include "MovieSceneSection.h"
#include "MovieSceneSequence.h"
#include "MovieSceneTrack.h"
#include "Sections/MovieSceneParameterSection.h"

namespace MurimAnimKeys
{
/** Which keys of a channel stay. None when one value is enough. */
struct FThinned
{
	FMovieSceneFloatChannel* Channel = nullptr;
	TArray<int32> Kept;
	float Tolerance = 0.0f;

	bool LosesKeys() const
	{
		return Kept.Num() < Channel->GetNumKeys();
	}
};

/** The fewest keys whose straight lines pass every dropped one within Tolerance. */
static TArray<int32> KeysToKeep(const TArrayView<const FFrameNumber> Times, const TArrayView<const FMovieSceneFloatValue> Values, const float Tolerance)
{
	TArray<int32> Kept = {0};
	double Least = -TNumericLimits<double>::Max();
	double Most = TNumericLimits<double>::Max();
	for (int32 Index = 1; Index < Values.Num(); ++Index)
	{
		if (Times[Index].Value <= Times[Index - 1].Value)
		{
			// Two keys at one time are a jump, and no line goes through it. Both stay, whatever lies before and after.
			if (Kept.Last() != Index - 1)
			{
				Kept.Add(Index - 1);
			}
			Kept.Add(Index);
			Least = -TNumericLimits<double>::Max();
			Most = TNumericLimits<double>::Max();
			continue;
		}
		const int32 From = Kept.Last();
		double Span = Times[Index].Value - Times[From].Value;
		double Slope = (static_cast<double>(Values[Index].Value) - Values[From].Value) / Span;
		if (Index > From + 1 && (Slope < Least || Slope > Most))
		{
			// The line from the last kept key would miss one in between. The key before this one stays and starts the next line.
			Kept.Add(Index - 1);
			Span = Times[Index].Value - Times[Index - 1].Value;
			Slope = (static_cast<double>(Values[Index].Value) - Values[Index - 1].Value) / Span;
			Least = -TNumericLimits<double>::Max();
			Most = TNumericLimits<double>::Max();
		}
		Least = FMath::Max(Least, Slope - Tolerance / Span);
		Most = FMath::Min(Most, Slope + Tolerance / Span);
	}
	if (Kept.Last() != Values.Num() - 1)
	{
		Kept.Add(Values.Num() - 1);
	}
	return Kept;
}

/** Looks at one channel. One that stays within the tolerance keeps one value and is done. */
static void Plan(FMovieSceneFloatChannel& Channel, const float Tolerance, TArray<FThinned>& Out)
{
	const TArrayView<const FMovieSceneFloatValue> Values = Channel.GetValues();
	if (Values.Num() < 2)
	{
		return;
	}
	float Low = Values[0].Value;
	float High = Low;
	for (const FMovieSceneFloatValue& Value : Values)
	{
		Low = FMath::Min(Low, Value.Value);
		High = FMath::Max(High, Value.Value);
	}
	if (High - Low <= 2.0f * Tolerance)
	{
		Channel.Reset();
		Channel.SetDefault(0.5f * (Low + High));
		return;
	}
	Out.Add({&Channel, KeysToKeep(Channel.GetTimes(), Values, Tolerance), Tolerance});
}

/** Looks at the bone tracks of a section, in the order in which UAnimationSequencerDataModel::Evaluate reads them. */
static void PlanAll(UMovieSceneParameterSection& Section, const FString& Prefix, const FVector2D Soft, const FVector2D Others, TArray<FThinned>& Out)
{
	for (FTransformParameterNameAndCurves& Curves : Section.GetTransformParameterNamesAndCurves())
	{
		const FVector2D Tolerance = Curves.ParameterName.ToString().StartsWith(Prefix) ? Soft : Others;
		if (Tolerance.IsZero())
		{
			continue;
		}
		for (FMovieSceneFloatChannel& Channel : Curves.Translation)
		{
			Plan(Channel, static_cast<float>(Tolerance.X), Out);
		}
		for (FMovieSceneFloatChannel& Channel : Curves.Rotation)
		{
			Plan(Channel, static_cast<float>(Tolerance.Y), Out);
		}
	}
}

/** The dropped key that the lines miss by the most, or INDEX_NONE while all of them are within the tolerance. */
static int32 FindMissed(const FThinned& Thinned)
{
	const TArrayView<const FFrameNumber> Times = Thinned.Channel->GetTimes();
	const TArrayView<const FMovieSceneFloatValue> Values = Thinned.Channel->GetValues();
	int32 Missed = INDEX_NONE;
	double Most = Thinned.Tolerance * 1.001; // Only for the rounding
	for (int32 Place = 1; Place < Thinned.Kept.Num(); ++Place)
	{
		const int32 From = Thinned.Kept[Place - 1];
		const int32 To = Thinned.Kept[Place];
		const double Span = Times[To].Value - Times[From].Value;
		for (int32 Index = From + 1; Index < To; ++Index)
		{
			const double Share = Span > 0.0 ? (Times[Index].Value - Times[From].Value) / Span : 0.0;
			const double Line = FMath::Lerp<double>(Values[From].Value, Values[To].Value, Share);
			if (const double Off = FMath::Abs(Values[Index].Value - Line); Off > Most)
			{
				Most = Off;
				Missed = Index;
			}
		}
	}
	return Missed;
}

/** Takes one more of the dropped keys back. */
static void RestoreFirst(TArray<int32>& Kept)
{
	for (int32 Place = 1; Place < Kept.Num(); ++Place)
	{
		if (Kept[Place] > Kept[Place - 1] + 1)
		{
			Kept.Insert(Kept[Place - 1] + 1, Place);
			return;
		}
	}
}

/**
 * Evaluate finds the two keys round a frame once, for the first channel that lacks some keys, and takes the same two in every other
 * channel with as many keys. So no other channel may have as many as the first one.
 */
static void KeepFirstApart(TArray<FThinned>& Channels)
{
	const FThinned* First = nullptr;
	for (FThinned& Thinned : Channels)
	{
		if (!Thinned.LosesKeys())
		{
			continue;
		}
		if (!First)
		{
			First = &Thinned;
		}
		else if (Thinned.Kept.Num() == First->Kept.Num())
		{
			// A key more bends the lines, and one that was close enough before may not be any longer. Each round takes a key
			// back, so the number only grows away from the first channel's.
			RestoreFirst(Thinned.Kept);
			for (int32 Missed = FindMissed(Thinned); Missed != INDEX_NONE; Missed = FindMissed(Thinned))
			{
				Thinned.Kept.Insert(Missed, Algo::LowerBound(Thinned.Kept, Missed));
			}
		}
	}
}

static void Apply(const FThinned& Thinned)
{
	TArray<FFrameNumber> Times;
	TArray<FMovieSceneFloatValue> Values;
	for (const int32 Index : Thinned.Kept)
	{
		Times.Add(Thinned.Channel->GetTimes()[Index]);
		Values.Add(Thinned.Channel->GetValues()[Index]);
	}
	Thinned.Channel->Set(MoveTemp(Times), MoveTemp(Values));
}
} // namespace MurimAnimKeys

int32 UMurimAnimKeysLibrary::ThinBoneKeys(UAnimSequence* Clip, const FString& Prefix, const FVector2D Soft, const FVector2D Others)
{
	const bool bTolerances = Soft.X >= 0.0 && Soft.Y >= 0.0 && Others.X >= 0.0 && Others.Y >= 0.0; // False for NaN too
	const UMovieSceneSequence* Sequence = Clip && bTolerances ? Cast<UMovieSceneSequence>(Clip->GetDataModelInterface().GetObject()) : nullptr;
	const UMovieScene* Scene = Sequence ? Sequence->GetMovieScene() : nullptr;
	if (!Scene)
	{
		return INDEX_NONE;
	}

	TArray<MurimAnimKeys::FThinned> Channels;
	for (const UMovieSceneTrack* Track : Scene->GetTracks())
	{
		for (UMovieSceneSection* Section : Track->GetAllSections())
		{
			UMovieSceneParameterSection* Parameters = Cast<UMovieSceneParameterSection>(Section);
			if (Parameters)
			{
				MurimAnimKeys::PlanAll(*Parameters, Prefix, Soft, Others, Channels);
			}
		}
	}
	MurimAnimKeys::KeepFirstApart(Channels);

	int32 Left = 0;
	for (const MurimAnimKeys::FThinned& Thinned : Channels)
	{
		Left += Thinned.Kept.Num();
		if (Thinned.LosesKeys())
		{
			MurimAnimKeys::Apply(Thinned);
		}
	}
	return Left;
}
