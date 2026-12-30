#pragma once

#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"

/** What the resident files have in common: strict numbers and strings and a bound on rows. */
namespace MurimResidentJson
{
constexpr int32 MostRows = 256;

inline bool ReadNumber(const FJsonObject& From, const TCHAR* Field, double& Out)
{
	const TSharedPtr<FJsonValue> Value = From.TryGetField(Field);
	return Value.IsValid() && Value->Type == EJson::Number && Value->TryGetNumber(Out) && FMath::IsFinite(Out);
}

inline bool ReadWhole(const FJsonObject& From, const TCHAR* Field, int32& Out)
{
	double Value = 0.0;
	if (!ReadNumber(From, Field, Value) || FMath::Abs(Value) > 1.0e6 || Value != FMath::RoundToDouble(Value))
	{
		return false;
	}
	Out = static_cast<int32>(Value);
	return true;
}

/** The engine's own readers would turn numbers and booleans into text. */
inline bool ReadString(const TSharedPtr<FJsonValue>& Value, FString& Out)
{
	return Value.IsValid() && Value->Type == EJson::String && Value->TryGetString(Out);
}

inline bool ReadString(const FJsonObject& From, const TCHAR* Field, FString& Out)
{
	return ReadString(From.TryGetField(Field), Out);
}

inline bool ReadStrings(const FJsonObject& From, const TCHAR* Field, TArray<FString>& Out)
{
	const TArray<TSharedPtr<FJsonValue>>* Values = nullptr;
	if (!From.TryGetArrayField(Field, Values) || !Values)
	{
		return false;
	}
	Out.Reset();
	for (const TSharedPtr<FJsonValue>& Value : *Values)
	{
		if (!ReadString(Value, Out.AddDefaulted_GetRef()))
		{
			return false;
		}
	}
	return true;
}
} // namespace MurimResidentJson
